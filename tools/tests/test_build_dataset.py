import csv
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

REAL_CSV = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "antt-radares-2026-10.csv")
HEADER = ("concessionaria;ano_do_pnv_snv;tipo_de_radar;rodovia;uf;km_m;Municipio;"
          "tipo_de_pista;sentido;situacao;data_da_inativacao;latitude;longitude;"
          "velocidade_leve;velocidade_pesado")


def line(tipo="Controlador", rodovia="BR-101", km="58,805", municipio="Campos",
         sentido="Crescente", situacao="Ativo", lat="-21,713412", lon="-41,308561",
         leve="60", pesado="80", uf="RJ"):
    return ";".join(["CONC", "2019", tipo, rodovia, uf, km, municipio, "Principal",
                     sentido, situacao, "", lat, lon, leve, pesado])


def read_text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write_csv(directory, lines, name="in.csv"):
    path = os.path.join(directory, name)
    with open(path, "w", encoding="iso-8859-1", newline="") as fh:
        fh.write(HEADER + "\r\n" + "\r\n".join(lines) + "\r\n")
    return path


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def run_build(self, lines):
        return bd.build(bd.read_rows(write_csv(self.tmp.name, lines)))

    def test_inactive_row_is_discarded_and_counted(self):
        radars, st = self.run_build([line(), line(situacao="Inativo", lat="-22,0", lon="-42,0")])
        self.assertEqual(len(radars), 1)
        self.assertEqual(st["discarded_inactive"], 1)

    def test_coordinates_outside_brazil_are_discarded_and_counted(self):
        radars, st = self.run_build([line(), line(lat="48,85", lon="2,35"),
                                     line(lat="0,0", lon="0,0", km="1,0"),
                                     line(lat="abc", lon="-42,0", km="2,0"),
                                     line(lat="", lon="", km="3,0")])
        self.assertEqual(len(radars), 1)
        self.assertEqual(st["discarded_out_of_brazil"], 2)
        self.assertEqual(st["discarded_invalid_coordinates"], 2)

    def test_decimal_comma_is_converted(self):
        radars, _ = self.run_build([line(km="58,805", lat="-21,713412", lon="-41,308561")])
        r = radars[0]
        self.assertEqual((r["lat"], r["lon"], r["km"]), (-21.713412, -41.308561, 58.805))
        self.assertEqual((r["limit_light"], r["limit_heavy"]), (60, 80))

    def test_duplicate_under_30m_same_direction_removed(self):
        # ~11 m de diferenca em latitude (0,0001 grau)
        radars, st = self.run_build([line(lat="-21,713400"), line(lat="-21,713500")])
        self.assertEqual(len(radars), 1)
        self.assertEqual(st["discarded_duplicates"], 1)

    def test_close_points_in_opposite_directions_are_kept(self):
        radars, st = self.run_build([line(sentido="Crescente"), line(sentido="Decrescente")])
        self.assertEqual(len(radars), 2)
        self.assertEqual(st["discarded_duplicates"], 0)

    def test_points_beyond_30m_are_kept(self):
        # 0,0005 grau de latitude ~ 55 m
        radars, _ = self.run_build([line(lat="-21,713400"), line(lat="-21,713900")])
        self.assertEqual(len(radars), 2)

    def test_haversine_known_distance(self):
        self.assertAlmostEqual(bd.haversine_m(0, 0, 0, 1), 111195, delta=100)
        self.assertEqual(bd.haversine_m(-21.7, -41.3, -21.7, -41.3), 0)

    def test_iso_8859_1_accents_survive(self):
        radars, _ = self.run_build([line(rodovia="BR-116 Ação", municipio="São João")])
        self.assertEqual(radars[0]["highway"], "BR-116 Ação")
        out = bd.serialize(radars).decode("utf-8")
        self.assertIn("Ação", out)

    def test_type_mapping_and_unknown_type_counted_as_other(self):
        radars, st = self.run_build([line(tipo="Controlador", km="1,0"), line(tipo="Redutor", km="2,0", lat="-22,0"),
                                     line(tipo="Coisa Nova", km="3,0", lat="-23,0")])
        self.assertEqual(sorted(r["type"] for r in radars), ["other", "speed_bump", "speed_controller"])
        self.assertEqual(st["type_other"], 1)
        for r in radars:
            self.assertIn(r["type"], bd.TYPES)

    def test_direction_is_not_invented_as_bearing(self):
        radars, _ = self.run_build([line(sentido="Crescente", km="1,0"),
                                    line(sentido="Decrescente", km="2,0", lat="-22,0"),
                                    line(sentido="Crescente/Decrescente", km="3,0", lat="-23,0")])
        self.assertEqual(sorted(r["direction"] for r in radars), ["both", "decreasing", "increasing"])
        self.assertTrue(all(r["bearing"] is None for r in radars))

    def test_unknown_direction_discarded_and_counted(self):
        radars, st = self.run_build([line(sentido="Lateral")])
        self.assertEqual(radars, [])
        self.assertEqual(st["discarded_unknown_direction"], 1)

    def test_schema_and_stable_id(self):
        a, _ = self.run_build([line()])
        b, _ = self.run_build([line(municipio="Outro nome")])
        self.assertEqual(list(a[0]), ["id", "lat", "lon", "type", "direction", "bearing",
                                      "limit_light", "limit_heavy", "source", "highway", "km",
                                      "uf", "confidence", "bearing_source"])
        self.assertEqual(a[0]["id"], b[0]["id"])
        self.assertEqual(len(a[0]["id"]), 12)

    def test_missing_limit_becomes_null(self):
        radars, _ = self.run_build([line(leve="", pesado="0")])
        self.assertIsNone(radars[0]["limit_light"])
        self.assertIsNone(radars[0]["limit_heavy"])

    def test_missing_required_column_fails(self):
        path = os.path.join(self.tmp.name, "bad.csv")
        with open(path, "w", encoding="iso-8859-1") as fh:
            fh.write("a;b\n1;2\n")
        with self.assertRaises(ValueError):
            bd.read_rows(path)

    def test_output_independent_of_input_order(self):
        lines = [line(km="1,0", lat="-21,0"), line(km="2,0", lat="-22,0"), line(km="3,0", lat="-23,0")]
        a, _ = self.run_build(lines)
        b, _ = self.run_build(list(reversed(lines)))
        self.assertEqual(bd.serialize(a), bd.serialize(b))


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def cli(self, csv_path, out, version="1.0.0", generated_at="2026-12-09T00:00:00Z"):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = bd.main(["--input", csv_path, "--out-dir", out, "--version", version,
                            "--generated-at", generated_at])
        self.assertEqual(code, 0)
        return buf.getvalue()

    def test_hash_is_reproducible_and_matches_manifest(self):
        path = write_csv(self.tmp.name, [line(), line(km="2,0", lat="-22,0"), line(situacao="Inativo")])
        out1, out2 = os.path.join(self.tmp.name, "o1"), os.path.join(self.tmp.name, "o2")
        report = self.cli(path, out1)
        self.cli(path, out2)
        with open(os.path.join(out1, "radars.json"), "rb") as f1, open(os.path.join(out2, "radars.json"), "rb") as f2:
            b1, b2 = f1.read(), f2.read()
        self.assertEqual(b1, b2)
        m1 = json.loads(read_text(os.path.join(out1, "manifest.json")))
        m2 = json.loads(read_text(os.path.join(out2, "manifest.json")))
        self.assertEqual(m1, m2)
        self.assertEqual(m1["sha256"], hashlib.sha256(b1).hexdigest())
        self.assertEqual(m1["count"], 2)
        self.assertEqual(m1["version"], "1.0.0")
        self.assertEqual(m1["generated_at"], "2026-12-09T00:00:00Z")
        self.assertEqual(m1["sources"][0]["name"], "ANTT - Dados dos Radares")
        self.assertEqual(m1["sources"][0]["license"], "CC BY")
        self.assertIn("descartadas (inativo): 1", report)

    def test_invalid_version_rejected(self):
        path = write_csv(self.tmp.name, [line()])
        with self.assertRaises(SystemExit):
            bd.main(["--input", path, "--out-dir", self.tmp.name, "--version", "abc"])


@unittest.skipUnless(os.path.exists(REAL_CSV), "CSV real ausente")
class RealDataTest(unittest.TestCase):
    def test_real_csv_counts_are_coherent(self):
        rows = bd.read_rows(REAL_CSV)
        radars, st = bd.build(rows)
        discarded = sum(st[k] for k in ("discarded_inactive", "discarded_invalid_coordinates",
                                        "discarded_out_of_brazil", "discarded_unknown_direction",
                                        "discarded_duplicates"))
        self.assertEqual(st["total_rows"], len(rows))
        self.assertEqual(len(radars) + discarded, len(rows))
        self.assertGreater(len(rows), 1200)
        self.assertGreater(len(radars), 1000)
        self.assertLessEqual(len(radars), len(rows))
        self.assertEqual(st["type_other"], 0, "tipo real sem regra de mapeamento")
        self.assertEqual(len({r["id"] for r in radars}), len(radars))
        for r in radars:
            self.assertTrue(bd.in_brazil(r["lat"], r["lon"]))
            self.assertIn(r["direction"], ("increasing", "decreasing", "both"))
            self.assertTrue(r["bearing"] is None or 0.0 <= r["bearing"] < 360.0)
        # nenhum par no mesmo sentido a menos de 30 m
        by_dir = {}
        for r in radars:
            by_dir.setdefault(r["direction"], []).append(r)
        for group in by_dir.values():
            group.sort(key=lambda r: r["lat"])
            for i, a in enumerate(group):
                for b in group[i + 1:]:
                    if (b["lat"] - a["lat"]) * 111320 > 30:
                        break
                    self.assertGreaterEqual(bd.haversine_m(a["lat"], a["lon"], b["lat"], b["lon"]), 30)

    def test_real_csv_reproducible(self):
        with tempfile.TemporaryDirectory() as d:
            m = []
            for n in ("a", "b"):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    bd.main(["--input", REAL_CSV, "--out-dir", os.path.join(d, n), "--version", "2026.12.0",
                             "--generated-at", "2026-12-09T00:00:00Z"])
                m.append(read_text(os.path.join(d, n, "manifest.json")))
            self.assertEqual(m[0], m[1])


if __name__ == "__main__":
    unittest.main()
