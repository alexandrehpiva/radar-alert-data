import csv
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build_dataset as bd  # noqa: E402
import cetsp_radars as cet  # noqa: E402
import fetch_cetsp  # noqa: E402

REAL_CSV = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data",
                        "cetsp-locais-fiscalizados-2026-11.csv")
HEADER = ["CÓDIGO LOCAL", "ATIVAÇÃO", "DESATIVAÇÃO", "NÚMERO DE SÉRIE", "DESCRIÇÃO DO LOCAL",
          "LATITUDE", "LONGITUDE", "FAIXAS", "TIPO", "METROLÓGICO", "VELOCIDADE",
          "FISCALIZA FAIXA AZUL", "CAPTURA", "REDUTOR", "ENQUADRAMENTO"]


def row(code="5399", desc="AVENIDA BRIGADEIRO FARIA LIMA (ITAIM/PINHEIROS), NUMERO 2537",
        lat="-23.57908398", lon="-46.6856420399999", enq="F; R; V; Z", speed="50 km/h", off=""):
    return {"CÓDIGO LOCAL": code, "ATIVAÇÃO": "2019-10-14", "DESATIVAÇÃO": off,
            "NÚMERO DE SÉRIE": "1", "DESCRIÇÃO DO LOCAL": desc, "LATITUDE": lat, "LONGITUDE": lon,
            "FAIXAS": "3", "TIPO": "FIXO", "METROLÓGICO": "SIM", "VELOCIDADE": speed,
            "FISCALIZA FAIXA AZUL": "Não", "CAPTURA": "T", "REDUTOR": "N", "ENQUADRAMENTO": enq}


def convert(rows):
    stats = cet.new_stats()
    return cet.convert(rows, bd.in_brazil, stats), stats


class ClassifyTest(unittest.TestCase):
    def test_given_speed_enforcement_when_classify_then_fixed(self):
        for text in ("V", "F; R; V; Z", "A; P; V", "EXE; F; R; V; VR"):
            self.assertEqual(cet.classify(text), "fixed", text)

    def test_given_only_red_light_or_crosswalk_when_classify_then_traffic_light(self):
        self.assertEqual(cet.classify("A; P"), "traffic_light")
        self.assertEqual(cet.classify("A"), "traffic_light")

    def test_given_other_enforcement_without_speed_or_light_when_classify_then_none(self):
        for text in ("F; R; Z", "CPE", "R; S", ""):
            self.assertIsNone(cet.classify(text), text)


class SpeedTest(unittest.TestCase):
    def test_given_single_value_when_parse_then_light_only(self):
        self.assertEqual(cet.parse_speed("50 km/h"), (50, None))
        self.assertEqual(cet.parse_speed("50 KM/H"), (50, None))

    def test_given_pairs_when_parse_then_light_is_highest_and_heavy_lowest(self):
        self.assertEqual(cet.parse_speed("90/60 km/h"), (90, 60))
        self.assertEqual(cet.parse_speed("60/50/50 km/h"), (60, 50))
        self.assertEqual(cet.parse_speed("50/40 km/h"), (50, 40))

    def test_given_equal_values_or_garbage_when_parse_then_no_heavy_or_null(self):
        self.assertEqual(cet.parse_speed("50/50 km/h"), (50, None))
        self.assertEqual(cet.parse_speed(""), (None, None))
        self.assertEqual(cet.parse_speed("n/d"), (None, None))
        self.assertEqual(cet.parse_speed("300 km/h"), (None, None))


class SingleDirectionTest(unittest.TestCase):
    def test_given_one_direction_pair_when_check_then_single(self):
        self.assertTrue(cet.single_direction("AV A (CENTRO/BAIRRO), NUMERO 10"))

    def test_given_opposite_or_two_pairs_when_check_then_not_single(self):
        self.assertFalse(cet.single_direction("RUA X (A/B), OPOSTO AO NUMERO 9"))
        self.assertFalse(cet.single_direction("AV A (CENTRO/BAIRRO), NUMERO 1/AV A (BAIRRO/CENTRO), NUMERO 2"))
        self.assertFalse(cet.single_direction("AV A X AV B"))


class ConvertTest(unittest.TestCase):
    def test_given_active_speed_row_when_convert_then_schema_matches_other_sources(self):
        radars, st = convert([row()])
        self.assertEqual(len(radars), 1)
        r = radars[0]
        self.assertEqual({k: v for k, v in r.items() if k != "id"},
                         {"lat": -23.579084, "lon": -46.685642, "type": "fixed", "direction": "both",
                          "bearing": None, "limit_light": 50, "limit_heavy": None, "source": "cetsp",
                          "highway": None, "km": None, "uf": "SP", "_single": True})
        self.assertRegex(r["id"], r"^cetsp-[0-9a-f]{10}$")
        self.assertEqual(st["cetsp_single_direction"], 1)

    def test_given_same_code_when_convert_twice_then_id_is_stable_and_codes_differ(self):
        a, _ = convert([row(code="5399")])
        b, _ = convert([row(code="5399", lat="-23.6")])
        c, _ = convert([row(code="5400")])
        self.assertEqual(a[0]["id"], b[0]["id"])
        self.assertNotEqual(a[0]["id"], c[0]["id"])

    def test_given_deactivated_row_when_convert_then_discarded_and_counted(self):
        radars, st = convert([row(), row(code="1", off="2024-01-31")])
        self.assertEqual(len(radars), 1)
        self.assertEqual(st["cetsp_discarded_inactive"], 1)

    def test_given_row_without_speed_or_light_when_convert_then_discarded_and_counted(self):
        radars, st = convert([row(enq="F; R; Z")])
        self.assertEqual(radars, [])
        self.assertEqual(st["cetsp_discarded_not_speed_or_light"], 1)

    def test_given_red_light_only_row_when_convert_then_traffic_light(self):
        radars, _ = convert([row(enq="A; P")])
        self.assertEqual(radars[0]["type"], "traffic_light")

    def test_given_bad_coordinates_when_convert_then_discarded_and_counted(self):
        radars, st = convert([row(lat="x"), row(code="2", lat="", lon=""),
                              row(code="3", lat="48.85", lon="2.35")])
        self.assertEqual(radars, [])
        self.assertEqual(st["cetsp_discarded_invalid_coordinates"], 2)
        self.assertEqual(st["cetsp_discarded_out_of_brazil"], 1)

    def test_given_dual_speed_when_convert_then_light_and_heavy(self):
        radars, _ = convert([row(speed="90/60 km/h")])
        self.assertEqual((radars[0]["limit_light"], radars[0]["limit_heavy"]), (90, 60))

    def test_given_missing_speed_when_convert_then_null_and_counted(self):
        radars, st = convert([row(speed="")])
        self.assertIsNone(radars[0]["limit_light"])
        self.assertEqual(st["cetsp_limit_null"], 1)

    def test_given_header_without_required_column_when_validate_then_error(self):
        with self.assertRaises(ValueError):
            cet.validate_header(["CÓDIGO LOCAL", "LATITUDE"])


@unittest.skipUnless(os.path.exists(REAL_CSV), "snapshot da CET-SP ausente (data/ e ignorado pelo git)")
class RealFileTest(unittest.TestCase):
    def test_given_real_2026_11_csv_when_convert_then_active_locations_with_unique_ids(self):
        with open(REAL_CSV, encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            cet.validate_header(reader.fieldnames)
            rows = list(reader)
        radars, st = convert(rows)
        self.assertEqual(st["cetsp_rows"], 2074)
        self.assertEqual(st["cetsp_discarded_inactive"], 1195)
        self.assertEqual(len(radars), 879 - st["cetsp_discarded_not_speed_or_light"])
        self.assertEqual(len(radars), 875)
        self.assertEqual(len({r["id"] for r in radars}), 875)
        self.assertTrue(all(bd.in_brazil(r["lat"], r["lon"]) for r in radars))
        self.assertEqual(st["cetsp_limit_null"], 0)


class FetchTest(unittest.TestCase):
    def test_given_several_resources_when_pick_then_latest_locais_csv_not_dictionary(self):
        pkg = {"success": True, "result": {"resources": [
            {"format": ".csv", "name": "FISCALIZACAO ELETRONICA: LOCAIS FISCALIZADOS 2026-11",
             "url": "new", "last_modified": "2026-11-23T18:42:24"},
            {"format": "CSV", "name": "Fiscalização Eletrônica - Locais Fiscalizados - 06-2026",
             "url": "old", "last_modified": "2026-06-22T15:53:23"},
            {"format": "CSV", "name": "Dicionário de Dados - Locais Fiscalizados",
             "url": "dic", "last_modified": "2026-12-01T00:00:00"},
            {"format": "XLSX", "name": "LOCAIS FISCALIZADOS 2026-11", "url": "xlsx",
             "last_modified": "2026-12-02T00:00:00"}]}}
        self.assertEqual(fetch_cetsp.pick_latest_csv(pkg)["url"], "new")

    def test_given_no_csv_or_unsuccessful_when_pick_then_fails(self):
        with self.assertRaises(ValueError):
            fetch_cetsp.pick_latest_csv({"success": True, "result": {"resources": []}})
        with self.assertRaises(ValueError):
            fetch_cetsp.pick_latest_csv({"success": False})

    def test_given_too_few_rows_or_bad_header_when_validate_then_fails(self):
        with self.assertRaises(ValueError):
            fetch_cetsp.validate("a,b\n1,2\n".encode("utf-8"))
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=HEADER)
        writer.writeheader()
        writer.writerow(row())
        with self.assertRaises(ValueError):
            fetch_cetsp.validate(buffer.getvalue().encode("utf-8"))

    @unittest.skipUnless(os.path.exists(REAL_CSV), "snapshot da CET-SP ausente (data/ e ignorado pelo git)")
    def test_given_real_csv_when_validate_then_counts_rows(self):
        with open(REAL_CSV, "rb") as fh:
            self.assertEqual(fetch_cetsp.validate(fh.read()), 2074)


if __name__ == "__main__":
    unittest.main()
