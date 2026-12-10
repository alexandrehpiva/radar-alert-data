import csv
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
import cetsp_radars as cet  # noqa: E402
import dersp_radars as der  # noqa: E402
import osm_radars as osm  # noqa: E402
import test_cetsp  # noqa: E402
import test_dersp  # noqa: E402

# Deslocamento em longitude a -23 graus: 0,00001 grau = ~1,02 m.
M = 0.00001 / 1.0237


def radar(rid, source, lat=-23.0, lon=-47.0, bearing=None, light=None, heavy=None, highway=None,
          single=False, typ="fixed"):
    return {"id": rid, "lat": lat, "lon": lon, "type": typ, "direction": "both", "bearing": bearing,
            "limit_light": light, "limit_heavy": heavy, "source": source, "highway": highway,
            "km": None, "_single": single}


def at(meters, **kw):
    """Radar deslocado `meters` metros a leste do ponto base."""
    return radar(lon=-47.0 + meters * M, **kw)


def stats():
    s = osm.new_stats()
    s.update(cet.new_stats())
    s.update(der.new_stats())
    return s


class MergeOfficialTest(unittest.TestCase):
    def test_given_official_within_40m_of_higher_priority_when_merge_then_lower_dropped(self):
        base = [radar("a", "antt")]
        s = stats()
        merged = bd.merge_official(base, [at(30, rid="d1", source="dersp"), at(60, rid="d2", source="dersp")],
                                   "dersp", s)
        self.assertEqual([r["id"] for r in merged], ["a", "d2"])
        self.assertEqual(s["dersp_discarded_near_official"], 1)

    def test_given_cetsp_near_dersp_when_merge_then_dersp_wins(self):
        base = [radar("d", "dersp")]
        s = stats()
        merged = bd.merge_official(base, [at(20, rid="c", source="cetsp")], "cetsp", s)
        self.assertEqual([r["id"] for r in merged], ["d"])
        self.assertEqual(s["cetsp_discarded_near_official"], 1)

    def test_given_same_source_duplicates_when_merge_then_only_under_10m_dropped(self):
        s = stats()
        merged = bd.merge_official([], [at(0, rid="c1", source="cetsp"), at(8, rid="c2", source="cetsp"),
                                        at(30, rid="c3", source="cetsp")], "cetsp", s)
        self.assertEqual([r["id"] for r in merged], ["c1", "c3"])
        self.assertEqual(s["cetsp_discarded_duplicates"], 1)

    def test_given_official_block_when_merge_then_base_unchanged_and_first(self):
        base = [radar("a", "antt", lat=-22.0), radar("b", "antt", lat=-21.0)]
        merged = bd.merge_official(base, [radar("c", "cetsp", lat=-30.0)], "cetsp", stats())
        self.assertEqual(merged[:2], base)


class MergeOsmWithOfficialTest(unittest.TestCase):
    def merge(self, base, found):
        s = stats()
        return bd.merge_osm(base, found, s), s

    def test_given_osm_within_25m_of_cetsp_when_merge_then_osm_dropped(self):
        cet_r = at(0, rid="c", source="cetsp")
        merged, s = self.merge([cet_r], [at(20, rid="osm-1", source="osm"), at(30, rid="osm-2", source="osm")])
        self.assertEqual([r["id"] for r in merged], ["c", "osm-2"])
        self.assertEqual(s["osm_discarded_near_cetsp"], 1)

    def test_given_osm_between_25m_and_40m_of_dersp_when_merge_then_dropped_for_dersp_only(self):
        merged, s = self.merge([at(0, rid="d", source="dersp")], [at(35, rid="osm-1", source="osm")])
        self.assertEqual([r["id"] for r in merged], ["d"])
        self.assertEqual(s["osm_discarded_near_dersp"], 1)
        merged, _ = self.merge([at(0, rid="c", source="cetsp")], [at(35, rid="osm-1", source="osm")])
        self.assertEqual(len(merged), 2)

    def test_given_single_direction_official_when_osm_at_25m_then_both_kept(self):
        merged, _ = self.merge([at(0, rid="c", source="cetsp", single=True)],
                               [at(25, rid="osm-1", source="osm", bearing=90.0)])
        self.assertEqual(len(merged), 2)

    def test_given_single_direction_official_and_osm_with_bearing_within_20m_when_merge_then_inherits(self):
        merged, s = self.merge([at(0, rid="c", source="cetsp", single=True)],
                               [at(10, rid="osm-1", source="osm", bearing=90.0)])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["bearing"], 90.0)
        self.assertEqual(s["osm_enriched_bearing"], 1)

    def test_given_two_direction_official_when_osm_has_bearing_then_bearing_not_inherited(self):
        merged, s = self.merge([at(0, rid="c", source="cetsp", single=False)],
                               [at(10, rid="osm-1", source="osm", bearing=90.0)])
        self.assertIsNone(merged[0]["bearing"])
        self.assertEqual(s["osm_enriched_bearing"], 0)

    def test_given_official_without_limit_and_highway_when_osm_matches_then_filled_never_overwritten(self):
        merged, s = self.merge(
            [at(0, rid="d", source="dersp", light=None, highway=None),
             radar("c", "cetsp", lat=-22.0, light=50, highway="X")],
            [at(10, rid="osm-1", source="osm", light=60, heavy=40, highway="SP 330"),
             radar("osm-2", "osm", lat=-22.0, light=70, highway="Y")])
        self.assertEqual((merged[0]["limit_light"], merged[0]["limit_heavy"], merged[0]["highway"]),
                         (60, 40, "SP 330"))
        self.assertEqual((merged[1]["limit_light"], merged[1]["highway"]), (50, "X"))
        self.assertEqual((s["osm_enriched_limit"], s["osm_enriched_highway"]), (1, 1))

    def test_given_antt_match_when_merge_then_antt_never_modified(self):
        antt = radar("a", "antt", light=80, highway="BR-116")
        before = dict(antt)
        merged, _ = self.merge([antt], [at(10, rid="osm-1", source="osm", light=60, bearing=90.0, highway="Z")])
        self.assertEqual(merged, [before])

    def test_given_known_opposite_bearings_when_merge_then_osm_kept_next_to_official(self):
        base = [at(0, rid="c", source="cetsp", bearing=90.0)]
        merged, _ = self.merge(base, [at(10, rid="osm-1", source="osm", bearing=270.0)])
        self.assertEqual(len(merged), 2)


class BuildIntegrationTest(unittest.TestCase):
    def test_given_all_sources_when_main_then_manifest_lists_attribution_and_order(self):
        header = ("concessionaria;ano_do_pnv_snv;tipo_de_radar;rodovia;uf;km_m;Municipio;"
                  "tipo_de_pista;sentido;situacao;data_da_inativacao;latitude;longitude;"
                  "velocidade_leve;velocidade_pesado")
        antt_row = "C;2019;Controlador;BR-116;SP;10,000;X;Principal;Crescente;Ativo;;-23,000000;-47,000000;80;60"
        with tempfile.TemporaryDirectory() as tmp:
            antt = os.path.join(tmp, "a.csv")
            with open(antt, "w", encoding="iso-8859-1", newline="") as fh:
                fh.write(header + "\r\n" + antt_row + "\r\n")
            cet_path = os.path.join(tmp, "c.csv")
            with open(cet_path, "w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=test_cetsp.HEADER)
                writer.writeheader()
                writer.writerow(test_cetsp.row(code="1", lat="-23.0", lon="-47.0001"))  # ~10 m da ANTT
                writer.writerow(test_cetsp.row(code="2", lat="-23.5", lon="-46.6"))
            der_path = os.path.join(tmp, "d.xlsx")
            test_dersp.write_xlsx(der_path, [test_dersp.drow(code="D1", coords="-22.0, -47.0")])
            osm_path = os.path.join(tmp, "o.json")
            with open(osm_path, "w", encoding="utf-8") as fh:
                json.dump({"elements": [{"type": "node", "id": 9001, "lat": -21.0, "lon": -47.0,
                                         "tags": {"highway": "speed_camera"}}]}, fh)
            out = os.path.join(tmp, "out")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = bd.main(["--input", antt, "--osm", osm_path, "--cetsp", cet_path, "--dersp", der_path,
                                "--out-dir", out, "--version", "1.2.3", "--generated-at", "2026-12-10T00:00:00Z"])
            with open(os.path.join(out, "radars.json"), encoding="utf-8") as fh:
                radars = json.load(fh)
            with open(os.path.join(out, "manifest.json"), encoding="utf-8") as fh:
                manifest = json.load(fh)
        self.assertEqual(code, 0)
        self.assertEqual([r["source"] for r in radars], ["antt", "dersp", "cetsp", "osm"])
        self.assertTrue(all(not k.startswith("_") for r in radars for k in r))
        self.assertEqual([s["license"] for s in manifest["sources"]], ["CC BY", "CC BY 4.0", "CC BY", "ODbL 1.0"])
        self.assertTrue(all("attribution" in s for s in manifest["sources"][1:]))
        self.assertEqual(manifest["count"], 4)
        self.assertIn("cetsp: linhas 2", buffer.getvalue())
        self.assertIn("dersp: linhas 1", buffer.getvalue())

    def test_given_dersp_and_cetsp_flags_omitted_when_main_then_unchanged_sources(self):
        # Sem as flags novas o resultado continua o de antes: so ANTT (cobertura em test_osm).
        radars, st = bd.build([])
        self.assertEqual(radars, [])
        self.assertNotIn("cetsp_rows", st)


if __name__ == "__main__":
    unittest.main()
