import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build_dataset as bd  # noqa: E402
import fetch_osm  # noqa: E402
import osm_radars as osm  # noqa: E402

# Elementos reais da Rodovia dos Bandeirantes (SP-348) e da SP-330, recortados do OSM
# (c) colaboradores do OpenStreetMap, ODbL 1.0. Nos extras dos testes usam ids 9xxx (sinteticos).
REAL_FIXTURE = os.path.join(HERE, "fixtures", "osm-real-sp.json")


def node(node_id, lat, lon, **tags):
    tags.setdefault("highway", "speed_camera")
    return {"type": "node", "id": node_id, "lat": lat, "lon": lon, "tags": tags}


def way(way_id, points, node_ids, **tags):
    """Via com geometria; `points` sao (lat, lon) na ordem de desenho."""
    tags.setdefault("highway", "primary")
    return {"type": "way", "id": way_id, "nodes": node_ids,
            "geometry": [{"lat": a, "lon": b} for a, b in points], "tags": tags}


def stats():
    s = osm.new_stats()
    return s


def convert(elements):
    s = stats()
    return osm.convert(elements, bd.in_brazil, s), s


def east_way(way_id, node_id, lat, lon, **tags):
    """Via reta de oeste para leste (azimute 90) com o radar no vertice do meio."""
    pts = [(lat, lon - 0.001), (lat, lon), (lat, lon + 0.001)]
    return way(way_id, pts, [node_id + 1, node_id, node_id + 2], **tags)


class ClassifyTest(unittest.TestCase):
    def test_given_tags_when_classify_then_maps_to_app_enum(self):
        cases = [
            ({"highway": "speed_camera"}, "fixed"),
            ({"highway": "speed_camera", "enforcement": "red_light_camera"}, "traffic_light"),
            ({"highway": "speed_camera", "enforcement": "red_light_camera;pedestrian_crossing"}, "traffic_light"),
            ({"highway": "traffic_signals", "enforcement": "traffic_signals"}, "traffic_light"),
            ({"highway": "speed_camera", "traffic_calming": "yes"}, "speed_bump"),
            ({"enforcement": "maxspeed"}, "fixed"),
            ({"highway": "speed_camera", "enforcement": "maxspeed;traffic_signals"}, "fixed"),
            ({"enforcement": "average_speed"}, "other"),
        ]
        for tags, expected in cases:
            with self.subTest(tags=tags):
                self.assertEqual(osm.classify(tags), expected)

    def test_given_other_enforcement_without_camera_when_classify_then_none(self):
        for tags in ({"enforcement": "maxheight"}, {"enforcement": "weight"}, {"highway": "crossing"}):
            with self.subTest(tags=tags):
                self.assertIsNone(osm.classify(tags))


class LimitTest(unittest.TestCase):
    def test_given_numeric_variants_when_parse_limit_then_int(self):
        self.assertEqual(osm.parse_limit("60"), 60)
        self.assertEqual(osm.parse_limit("40kmh"), 40)
        self.assertEqual(osm.parse_limit(" 50 km/h "), 50)

    def test_given_ambiguous_values_when_parse_limit_then_none(self):
        for text in ("", None, "BR:urban", "50;60", "60 mph", "200", "0", "signals"):
            with self.subTest(text=text):
                self.assertIsNone(osm.parse_limit(text))


class ConvertTest(unittest.TestCase):
    def test_given_real_bandeirantes_camera_when_convert_then_bearing_from_oneway_and_limits(self):
        with open(REAL_FIXTURE, encoding="utf-8") as fh:
            elements = json.load(fh)["elements"]
        radars, s = convert(elements)
        by_id = {r["id"]: r for r in radars}
        camera = by_id["osm-3011571333"]
        self.assertEqual(camera["source"], "osm")
        self.assertEqual(camera["type"], "fixed")
        self.assertEqual(camera["direction"], "both")
        self.assertEqual(camera["limit_light"], 120)
        self.assertEqual(camera["limit_heavy"], 90)
        self.assertEqual(camera["highway"], "SP-348")
        self.assertIsNone(camera["km"])
        self.assertIsNotNone(camera["bearing"])
        self.assertEqual(len(radars), 4)
        self.assertEqual(s["osm_bearing_from_oneway"], 4)
        self.assertEqual(by_id["osm-11373352350"]["highway"], "SP-330")

    def test_given_node_on_oneway_east_when_convert_then_bearing_90(self):
        elements = [node(9001, -23.0, -47.0, maxspeed="60"), east_way(9101, 9001, -23.0, -47.0, oneway="yes")]
        radars, _ = convert(elements)
        self.assertAlmostEqual(radars[0]["bearing"], 90.0, delta=0.5)

    def test_given_oneway_minus_one_when_convert_then_bearing_reversed(self):
        elements = [node(9001, -23.0, -47.0), east_way(9101, 9001, -23.0, -47.0, oneway="-1")]
        radars, _ = convert(elements)
        self.assertAlmostEqual(radars[0]["bearing"], 270.0, delta=0.5)

    def test_given_motorway_without_oneway_tag_when_convert_then_implicit_oneway(self):
        elements = [node(9001, -23.0, -47.0), east_way(9101, 9001, -23.0, -47.0, highway="motorway")]
        radars, _ = convert(elements)
        self.assertAlmostEqual(radars[0]["bearing"], 90.0, delta=0.5)

    def test_given_junction_of_conflicting_oneways_when_convert_then_bearing_null(self):
        north = way(9102, [(-23.001, -47.0), (-23.0, -47.0), (-22.999, -47.0)], [9202, 9001, 9203], oneway="yes")
        elements = [node(9001, -23.0, -47.0), east_way(9101, 9001, -23.0, -47.0, oneway="yes"), north]
        radars, s = convert(elements)
        self.assertIsNone(radars[0]["bearing"])
        self.assertEqual(s["osm_bearing_null"], 1)

    def test_given_two_way_road_without_tag_when_convert_then_bearing_null(self):
        elements = [node(9001, -23.0, -47.0), east_way(9101, 9001, -23.0, -47.0)]
        radars, s = convert(elements)
        self.assertIsNone(radars[0]["bearing"])
        self.assertEqual(s["osm_bearing_null"], 1)

    def test_given_direction_tag_on_two_way_road_when_convert_then_bearing_from_tag(self):
        cases = [("forward", 90.0), ("backward", 270.0), ("45", 45.0), ("SW", 225.0)]
        for value, expected in cases:
            with self.subTest(direction=value):
                elements = [node(9001, -23.0, -47.0, direction=value), east_way(9101, 9001, -23.0, -47.0)]
                radars, s = convert(elements)
                self.assertAlmostEqual(radars[0]["bearing"], expected, delta=0.5)
                self.assertEqual(s["osm_bearing_from_tag"], 1)

    def test_given_unusable_direction_tag_when_convert_then_bearing_null(self):
        for value in ("both", "banana", "725"):
            with self.subTest(direction=value):
                radars, _ = convert([node(9001, -23.0, -47.0, direction=value)])
                self.assertIsNone(radars[0]["bearing"])

    def test_given_oneway_road_and_direction_tag_when_convert_then_road_wins(self):
        elements = [node(9001, -23.0, -47.0, direction="270"),
                    east_way(9101, 9001, -23.0, -47.0, oneway="yes")]
        radars, s = convert(elements)
        self.assertAlmostEqual(radars[0]["bearing"], 90.0, delta=0.5)
        self.assertEqual(s["osm_bearing_from_tag"], 0)

    def test_given_node_without_maxspeed_when_convert_then_limit_from_way(self):
        elements = [node(9001, -23.0, -47.0), east_way(9101, 9001, -23.0, -47.0, maxspeed="80")]
        radars, s = convert(elements)
        self.assertEqual(radars[0]["limit_light"], 80)
        self.assertEqual(s["osm_limit_from_way"], 1)

    def test_given_no_limit_anywhere_when_convert_then_null_and_counted(self):
        radars, s = convert([node(9001, -23.0, -47.0, maxspeed="BR:urban")])
        self.assertIsNone(radars[0]["limit_light"])
        self.assertEqual(s["osm_limit_null"], 1)

    def test_given_footway_only_when_convert_then_ignored_as_road_context(self):
        elements = [node(9001, -23.0, -47.0), east_way(9101, 9001, -23.0, -47.0, highway="footway", oneway="yes")]
        radars, _ = convert(elements)
        self.assertIsNone(radars[0]["bearing"])
        self.assertIsNone(radars[0]["highway"])

    def test_given_non_enforcement_and_outside_brazil_when_convert_then_discarded_and_counted(self):
        elements = [node(9001, -23.0, -47.0, highway="crossing", enforcement="maxheight"),
                    node(9002, 48.85, 2.35),
                    node(9003, -23.0, -47.1)]
        radars, s = convert(elements)
        self.assertEqual([r["id"] for r in radars], ["osm-9003"])
        self.assertEqual(s["osm_discarded_not_enforcement"], 1)
        self.assertEqual(s["osm_discarded_out_of_brazil"], 1)

    def test_given_converted_radar_when_inspect_keys_then_same_schema_as_antt(self):
        radars, _ = convert([node(9001, -23.0, -47.0)])
        antt, _ = bd.build([])
        self.assertEqual(list(radars[0]), ["id", "lat", "lon", "type", "direction", "bearing",
                                           "limit_light", "limit_heavy", "source", "highway", "km",
                                           "uf", "bearing_source"])
        self.assertEqual(antt, [])


def antt_radar(lat, lon, bearing=None, direction="increasing"):
    return {"id": "a%.5f" % lat, "lat": lat, "lon": lon, "type": "speed_controller",
            "direction": direction, "bearing": bearing, "limit_light": 80, "limit_heavy": 60,
            "source": "antt", "highway": "BR-116", "km": 10.0}


def osm_radar(node_id, lat, lon, bearing=None):
    return {"id": "osm-%d" % node_id, "lat": lat, "lon": lon, "type": "fixed", "direction": "both",
            "bearing": bearing, "limit_light": 60, "limit_heavy": None, "source": "osm",
            "highway": None, "km": None}


class MergeTest(unittest.TestCase):
    def merge(self, antt, found):
        s = osm.new_stats()
        return bd.merge_osm(antt, found, s), s

    def test_given_osm_within_40m_of_antt_when_merge_then_antt_wins(self):
        antt = [antt_radar(-23.0, -47.0)]
        near = osm_radar(1, -23.0, -47.0 + 0.00035)  # ~36 m
        far = osm_radar(2, -23.0, -47.0 + 0.0005)  # ~51 m
        merged, s = self.merge(antt, [near, far])
        self.assertEqual([r["id"] for r in merged], [antt[0]["id"], "osm-2"])
        self.assertEqual(s["osm_discarded_near_antt"], 1)

    def test_given_osm_near_antt_but_opposite_bearing_when_merge_then_kept(self):
        antt = [antt_radar(-23.0, -47.0, bearing=90.0)]
        merged, _ = self.merge(antt, [osm_radar(1, -23.0, -47.0002, bearing=270.0)])
        self.assertEqual(len(merged), 2)

    def test_given_same_carriageway_duplicate_when_merge_then_one_kept_preferring_known_bearing(self):
        a = osm_radar(1, -23.0, -47.0, bearing=None)
        b = osm_radar(2, -23.0, -47.0 + 0.0001, bearing=90.0)  # ~10 m
        merged, s = self.merge([], [a, b])
        self.assertEqual([r["id"] for r in merged], ["osm-2"])
        self.assertEqual(s["osm_discarded_duplicates"], 1)

    def test_given_opposite_carriageways_15m_apart_when_merge_then_both_kept(self):
        a = osm_radar(1, -23.0, -47.0, bearing=90.0)
        b = osm_radar(2, -23.00013, -47.0, bearing=270.0)  # ~14 m
        merged, _ = self.merge([], [a, b])
        self.assertEqual(len(merged), 2)

    def test_given_antt_radars_when_merge_then_antt_block_unchanged_and_first(self):
        antt = [antt_radar(-23.0, -47.0), antt_radar(-22.0, -47.0)]
        merged, _ = self.merge(antt, [osm_radar(5, -21.0, -47.0)])
        self.assertEqual(merged[:2], antt)


class BuildIntegrationTest(unittest.TestCase):
    def run_main(self, args):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = bd.main(args)
        return code, buffer.getvalue()

    def write_inputs(self, directory):
        header = ("concessionaria;ano_do_pnv_snv;tipo_de_radar;rodovia;uf;km_m;Municipio;"
                  "tipo_de_pista;sentido;situacao;data_da_inativacao;latitude;longitude;"
                  "velocidade_leve;velocidade_pesado")
        row = "CONC;2019;Controlador;BR-116;SP;10,000;X;Principal;Crescente;Ativo;;-23,000000;-47,000000;80;60"
        csv_path = os.path.join(directory, "in.csv")
        with open(csv_path, "w", encoding="iso-8859-1", newline="") as fh:
            fh.write(header + "\r\n" + row + "\r\n")
        osm_path = os.path.join(directory, "osm.json")
        elements = [node(9001, -23.0, -47.0 + 0.0002),  # ~20 m do radar da ANTT
                    node(9002, -23.5, -46.8, maxspeed="120")]
        with open(osm_path, "w", encoding="utf-8") as fh:
            json.dump({"elements": elements}, fh)
        return csv_path, osm_path

    def test_given_antt_and_osm_when_main_then_merged_dataset_and_manifest_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, osm_path = self.write_inputs(tmp)
            out = os.path.join(tmp, "out")
            code, text = self.run_main(["--input", csv_path, "--osm", osm_path, "--out-dir", out,
                                        "--version", "1.2.3", "--generated-at", "2026-12-09T00:00:00Z"])
            self.assertEqual(code, 0)
            with open(os.path.join(out, "radars.json"), encoding="utf-8") as fh:
                radars = json.load(fh)
            with open(os.path.join(out, "manifest.json"), encoding="utf-8") as fh:
                manifest = json.load(fh)
        self.assertEqual([r["source"] for r in radars], ["antt", "osm"])
        self.assertEqual(radars[1]["id"], "osm-9002")
        self.assertEqual(manifest["count"], 2)
        self.assertEqual([s["name"] for s in manifest["sources"]],
                         ["ANTT - Dados dos Radares", "OpenStreetMap"])
        self.assertEqual(manifest["sources"][1]["license"], "ODbL 1.0")
        self.assertIn("radares por fonte", text)
        self.assertEqual(len({r["id"] for r in radars}), 2)

    def test_given_no_osm_flag_when_main_then_output_identical_to_antt_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, _ = self.write_inputs(tmp)
            outs = []
            for name in ("a", "b"):
                out = os.path.join(tmp, name)
                self.run_main(["--input", csv_path, "--out-dir", out, "--version", "1.2.3",
                               "--generated-at", "2026-12-09T00:00:00Z"])
                with open(os.path.join(out, "radars.json"), "rb") as fh:
                    outs.append(fh.read())
            with open(os.path.join(tmp, "a", "manifest.json"), encoding="utf-8") as fh:
                manifest = json.load(fh)
        self.assertEqual(outs[0], outs[1])
        self.assertEqual(len(manifest["sources"]), 1)


class FetchOsmTest(unittest.TestCase):
    def test_given_state_when_build_query_then_targets_iso_area_and_ways(self):
        query = fetch_osm.build_query("SP")
        self.assertIn('"ISO3166-2"="BR-SP"', query)
        self.assertIn("speed_camera", query)
        self.assertIn("way(bn.c)", query)

    def test_given_full_elements_when_slim_then_keeps_only_used_tags(self):
        raw = [{"type": "node", "id": 1, "lat": -23.0, "lon": -47.0, "tags": {"highway": "speed_camera", "name": "x"}},
               {"type": "way", "id": 2, "nodes": [1], "geometry": [{"lat": -23.0, "lon": -47.0}],
                "bounds": {}, "tags": {"highway": "primary", "name": "y", "oneway": "yes"}},
               {"type": "way", "id": 3, "nodes": [1], "tags": {"highway": "primary"}}]
        slim = fetch_osm.slim(raw)
        self.assertEqual(len(slim), 2)
        self.assertEqual(slim[0]["tags"], {"highway": "speed_camera"})
        self.assertEqual(slim[1]["tags"], {"highway": "primary", "oneway": "yes"})
        self.assertNotIn("bounds", slim[1])

    def test_given_overlapping_chunks_when_merge_then_unique_and_sorted(self):
        a = {"type": "node", "id": 2}
        b = {"type": "node", "id": 1}
        merged = fetch_osm.merge([[a, b], [dict(a)]])
        self.assertEqual([e["id"] for e in merged], [1, 2])

    def test_given_too_few_nodes_when_validate_then_error(self):
        with self.assertRaises(ValueError):
            fetch_osm.validate({"elements": [{"type": "node", "id": 1}]}, 5000)
        self.assertEqual(fetch_osm.validate({"elements": [{"type": "node", "id": 1}]}, 1), 1)

    def test_given_failing_first_mirror_when_fetch_state_then_retries_next_endpoint(self):
        calls = []

        def fake_post(endpoint, query):
            calls.append(endpoint)
            if len(calls) == 1:
                raise OSError("502")
            return {"elements": []}

        with mock.patch.object(fetch_osm, "_post", fake_post), redirect_stderr_null():
            result = fetch_osm.fetch_state("SP", endpoints=("https://a", "https://b"), sleep=lambda s: None)
        self.assertEqual(result, {"elements": []})
        self.assertEqual(calls, ["https://a", "https://b"])

    def test_given_all_attempts_fail_when_fetch_state_then_raises(self):
        with mock.patch.object(fetch_osm, "_post", side_effect=OSError("down")), redirect_stderr_null():
            with self.assertRaises(RuntimeError):
                fetch_osm.fetch_state("SP", endpoints=("https://a",), attempts=2, sleep=lambda s: None)


def redirect_stderr_null():
    from contextlib import redirect_stderr
    return redirect_stderr(io.StringIO())


if __name__ == "__main__":
    unittest.main()
