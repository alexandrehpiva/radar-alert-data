import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build_dataset as bd  # noqa: E402
import test_build_dataset as tbd  # noqa: E402
import test_municipal as tm  # noqa: E402
import uf_lookup  # noqa: E402

if not os.path.exists(uf_lookup.DEFAULT_PATH):
    # A malha nao e versionada: baixe com tools/fetch_ibge.py (o workflow faz isso antes dos testes).
    raise unittest.SkipTest("malha do IBGE ausente: rode tools/fetch_ibge.py")
LOOKUP = uf_lookup.UfLookup.load()
OLD_APP_FIELDS = ("id", "lat", "lon", "type", "direction", "bearing", "limit_light", "limit_heavy",
                  "source", "highway", "km")


def osm_node(node_id, lat, lon, uf=None, **tags):
    tags.setdefault("highway", "speed_camera")
    node = {"type": "node", "id": node_id, "lat": lat, "lon": lon, "tags": tags}
    if uf:
        node["uf"] = uf
    return node


def build(lines=(), osm=None, municipal=None):
    """Roda o build com linhas de CSV da ANTT (texto, como em test_build_dataset.line) e as demais fontes."""
    with tempfile.TemporaryDirectory() as tmp:
        rows = bd.read_rows(tbd.write_csv(tmp, list(lines)))
    return bd.build(rows, osm_elements=osm, municipal_rows=municipal, lookup=LOOKUP)


class ContractTest(unittest.TestCase):
    def test_given_build_when_read_with_the_fields_of_app_0_7_0_then_all_present_in_the_same_order(self):
        radars, _ = build([tbd.line()])
        self.assertEqual(list(radars[0])[:len(OLD_APP_FIELDS)], list(OLD_APP_FIELDS))
        self.assertEqual(list(radars[0])[len(OLD_APP_FIELDS):], ["uf", "confidence", "bearing_source"])

    def test_given_written_files_when_parse_as_the_old_app_does_then_extra_keys_are_ignorable(self):
        with tempfile.TemporaryDirectory() as d:
            radars, _ = build([tbd.line()])
            bd.write_outputs(radars, d, "2026.12.10", "2026-12-10T12:00:00Z")
            parsed = json.load(open(os.path.join(d, "radars.json"), encoding="utf-8"))
            manifest = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
        for key in OLD_APP_FIELDS:
            self.assertIn(key, parsed[0])
        for key in ("version", "sha256", "generated_at", "count", "sources"):
            self.assertIn(key, manifest)


class FieldsTest(unittest.TestCase):
    def test_given_antt_radar_when_build_then_uf_from_source_high_confidence_and_bearing_source(self):
        radars, _ = build([tbd.line(uf="PR", km="1,0"), tbd.line(uf="PR", km="2,0", lat="-22,0")])
        r = radars[0]
        self.assertEqual((r["uf"], r["confidence"]), ("PR", "high"))

    def test_given_osm_node_with_uf_tag_when_build_then_uses_the_tag_not_the_mesh(self):
        radars, stats = build(osm=[osm_node(9001, -23.55, -46.63, uf="RJ", maxspeed="60")])
        self.assertEqual(radars[0]["uf"], "RJ")
        self.assertEqual(stats["uf_from_lookup"], 0)

    def test_given_osm_node_without_uf_when_build_then_uf_from_ibge_mesh_and_counted(self):
        radars, stats = build(osm=[osm_node(9001, -23.55, -46.63, maxspeed="60")])
        self.assertEqual(radars[0]["uf"], "SP")
        self.assertEqual(stats["uf_from_lookup"], 1)

    def test_given_osm_node_offshore_when_build_then_uf_null_and_counted_as_unassigned(self):
        radars, stats = build(osm=[osm_node(9002, -25.0, -40.0)])
        self.assertIsNone(radars[0]["uf"])
        self.assertEqual(stats["uf_unassigned"], 1)

    def test_given_osm_radars_when_build_then_confidence_depends_on_limit(self):
        radars, _ = build(osm=[osm_node(9001, -23.0, -47.0, maxspeed="60"), osm_node(9002, -22.0, -47.0)])
        by_id = {r["id"]: r for r in radars}
        self.assertEqual(by_id["osm-9001"]["confidence"], "medium")
        self.assertEqual(by_id["osm-9002"]["confidence"], "low")

    def test_given_official_without_limit_when_build_then_confidence_medium(self):
        rows = [tm.ept_row(limit="")]
        radars, _ = build(municipal={"eptc": rows})
        self.assertEqual((radars[0]["confidence"], radars[0]["limit_light"]), ("medium", None))

    def test_given_estimated_antt_bearing_when_build_then_bearing_source_is_antt_neighbors(self):
        lines = [tbd.line(km="%d,0" % k, lat="%s" % ("-22,%d" % (10 + k)), lon="-47,0", sentido="Crescente")
                 for k in range(1, 4)]
        radars, _ = build(lines)
        with_bearing = [r for r in radars if r["bearing"] is not None]
        self.assertTrue(with_bearing)
        self.assertTrue(all(r["bearing_source"] == "antt_neighbors" for r in with_bearing))
        self.assertTrue(all(r["bearing_source"] is None for r in radars if r["bearing"] is None))

    def test_given_osm_oneway_road_when_build_then_bearing_source_is_osm_oneway(self):
        elements = [osm_node(9001, -23.0, -47.0, maxspeed="60"),
                    {"type": "way", "id": 1, "nodes": [9001, 9100], "geometry": [
                        {"lat": -23.0, "lon": -47.0}, {"lat": -22.99, "lon": -47.0}],
                     "tags": {"highway": "primary", "oneway": "yes"}}]
        radars, _ = build(osm=elements)
        self.assertEqual((radars[0]["bearing"], radars[0]["bearing_source"]), (0.0, "osm_oneway"))

    def test_given_municipal_single_direction_radar_and_osm_oneway_when_build_then_bearing_inherited(self):
        rows = [tm.pbh_row()]
        pbh_radars, _ = build(municipal={"pbh": rows})
        lat, lon = pbh_radars[0]["lat"], pbh_radars[0]["lon"]
        elements = [osm_node(9001, lat, lon + 0.00005, uf="MG", maxspeed="50"),
                    {"type": "way", "id": 1, "nodes": [9001, 9100], "geometry": [
                        {"lat": lat, "lon": lon + 0.00005}, {"lat": lat + 0.01, "lon": lon + 0.00005}],
                     "tags": {"highway": "primary", "oneway": "yes"}}]
        radars, stats = build(municipal={"pbh": rows}, osm=elements)
        self.assertEqual(len(radars), 1)
        self.assertEqual((radars[0]["source"], radars[0]["bearing_source"]), ("pbh", "osm_inherited"))
        self.assertEqual(stats["osm_discarded_near_pbh"], 1)

    def test_given_municipal_radar_near_antt_when_build_then_antt_wins(self):
        antt, _ = build([tbd.line(lat="-19,901045", lon="-43,993888", uf="MG")])
        radars, stats = build([tbd.line(lat="-19,901045", lon="-43,993888", uf="MG")],
                              municipal={"pbh": [tm.pbh_row()]})
        self.assertEqual([r["source"] for r in radars], ["antt"])
        self.assertEqual(stats["pbh_discarded_near_official"], 1)
        self.assertEqual(len(antt), 1)


class OutputFilesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, radars, generated_at="2026-12-10T12:00:00Z", name="o"):
        out = os.path.join(self.tmp.name, name)
        manifest = bd.write_outputs(radars, out, "2026.12.10", generated_at, [bd.SOURCE])
        return out, manifest

    def mixed(self):
        radars, _ = build([tbd.line(uf="PR"), tbd.line(uf="SC", km="2,0", lat="-27,0", lon="-49,0")],
                          municipal={"recife": [tm.rec_row()]})
        return radars

    def test_given_radars_of_three_ufs_when_write_then_one_file_per_uf_and_union_is_radars_json(self):
        out, manifest = self.write(self.mixed())
        self.assertEqual(sorted(manifest["ufs"]), ["PE", "PR", "SC"])
        union = []
        for uf in sorted(manifest["ufs"]):
            union += json.load(open(os.path.join(out, "radars-%s.json" % uf), encoding="utf-8"))
        everything = json.load(open(os.path.join(out, "radars.json"), encoding="utf-8"))
        self.assertEqual(sorted(r["id"] for r in union), sorted(r["id"] for r in everything))
        self.assertEqual(manifest["count"], sum(u["count"] for u in manifest["ufs"].values()))

    def test_given_uf_files_when_check_manifest_then_sha256_and_count_match_the_bytes(self):
        out, manifest = self.write(self.mixed())
        for uf, entry in manifest["ufs"].items():
            raw = open(os.path.join(out, entry["file"]), "rb").read()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), entry["sha256"])
            self.assertEqual(len(json.loads(raw)), entry["count"])

    def test_given_generation_at_other_day_when_write_then_content_hash_same_but_bytes_differ(self):
        _, m1 = self.write(self.mixed(), "2026-12-10T12:00:00Z", "a")
        _, m2 = self.write(self.mixed(), "2026-12-17T12:00:00Z", "b")
        self.assertEqual(m1["content_sha256"], m2["content_sha256"])
        self.assertNotEqual(m1["sha256"], m2["sha256"])
        for uf in m1["ufs"]:
            self.assertEqual(m1["ufs"][uf]["content_sha256"], m2["ufs"][uf]["content_sha256"])

    def test_given_changed_radar_when_write_then_content_hash_changes(self):
        radars = self.mixed()
        _, m1 = self.write(radars, name="a")
        radars[0] = dict(radars[0], limit_light=99)
        _, m2 = self.write(radars, name="b")
        self.assertNotEqual(m1["content_sha256"], m2["content_sha256"])

    def test_given_source_windows_when_write_then_verified_at_and_valid_until_per_record(self):
        out, _ = self.write(self.mixed(), "2026-12-10T12:00:00Z")
        for r in json.load(open(os.path.join(out, "radars.json"), encoding="utf-8")):
            self.assertEqual(r["verified_at"], "2026-12-10")
            days = bd.VALIDITY_DAYS[r["source"]]
            self.assertEqual(r["valid_until"], str(bd.date(2026, 12, 10) + bd.timedelta(days=days)))

    def test_given_stale_uf_file_in_out_dir_when_write_then_it_is_removed(self):
        out, _ = self.write(self.mixed())
        open(os.path.join(out, "radars-XX.json"), "w").write("[]")
        bd.write_outputs(self.mixed(), out, "2026.12.10", "2026-12-10T12:00:00Z", [bd.SOURCE])
        self.assertFalse(os.path.exists(os.path.join(out, "radars-XX.json")))

    def test_given_radar_without_uf_when_write_then_only_in_radars_json_and_counted(self):
        radars, _ = build(osm=[osm_node(9002, -25.0, -40.0)])
        out, manifest = self.write(radars)
        self.assertEqual((manifest["ufs"], manifest["unassigned_uf"], manifest["count"]), ({}, 1, 1))

    @unittest.skipUnless(all(os.path.exists(p) for p in (
        tbd.REAL_CSV, tm.PBH_CSV, tm.RECIFE_CSV, tm.EPTC_DBF,
        os.path.join(os.path.dirname(tbd.REAL_CSV), "dersp-radares-2026-08.xlsx"),
        os.path.join(os.path.dirname(tbd.REAL_CSV), "cetsp-locais-fiscalizados-2026-11.csv"))),
        "snapshots das fontes ausentes (data/ e ignorado pelo git)")
    def test_given_cli_with_all_sources_when_run_twice_then_outputs_identical(self):
        data = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data")
        args = ["--input", os.path.join(data, "antt-radares-2026-10.csv"),
                "--dersp", os.path.join(data, "dersp-radares-2026-08.xlsx"),
                "--cetsp", os.path.join(data, "cetsp-locais-fiscalizados-2026-11.csv"),
                "--pbh", tm.PBH_CSV, "--recife", tm.RECIFE_CSV, "--eptc", tm.EPTC_DBF,
                "--version", "2026.12.10", "--generated-at", "2026-12-10T12:00:00Z"]
        out = []
        for name in ("a", "b"):
            d = os.path.join(self.tmp.name, name)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(bd.main(args + ["--out-dir", d]), 0)
            out.append(d)
        self.assertEqual(sorted(os.listdir(out[0])), sorted(os.listdir(out[1])))
        for name in os.listdir(out[0]):
            self.assertEqual(open(os.path.join(out[0], name), "rb").read(),
                             open(os.path.join(out[1], name), "rb").read(), name)
        manifest = json.load(open(os.path.join(out[0], "manifest.json"), encoding="utf-8"))
        names = [s["name"] for s in manifest["sources"]]
        self.assertEqual(len(names), 6)
        self.assertEqual({s["name"]: s["date"] for s in manifest["sources"]}[
            "CET-SP - Fiscalizacao Eletronica, Locais Fiscalizados"], "2026-11-23")
        self.assertTrue({"MG", "PE", "RS", "SP"} <= set(manifest["ufs"]))


class SourceDateTest(unittest.TestCase):
    def test_given_sidecar_with_last_modified_when_read_then_date(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.csv")
            open(path + ".sha256", "w").write("abc  x.csv\n# last_modified: 2026-11-23T18:42:24.7\n")
            self.assertEqual(bd.source_date(path), "2026-11-23")

    def test_given_no_sidecar_when_read_then_none(self):
        self.assertIsNone(bd.source_date("/nao/existe.csv"))


if __name__ == "__main__":
    unittest.main()
