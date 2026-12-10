import csv
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build_dataset as bd  # noqa: E402
import eptc_radars as ept  # noqa: E402
import pbh_radars as pbh  # noqa: E402
import recife_radars as rec  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data")
PBH_CSV = os.path.join(DATA, "pbh-fiscalizacao-eletronica-2026-11.csv")
RECIFE_CSV = os.path.join(DATA, "recife-equipamentos-fiscalizacao-2026-03.csv")
EPTC_DBF = os.path.join(DATA, "eptc-equipamentos-fiscalizacao-2026-12.dbf")


def pbh_row(code="1754", tipo="Controlador Eletrônico de Velocidade", speed="50", single="Único",
            geom="POINT (605314.40 7799154.22)"):
    return {"ID_FISCALIZACAO_ELETRONICA": code, "DESC_LOC_CONTROLADOR_TRANSITO": "Av. X, 100",
            "DESC_TIPO_CONTROLADOR_TRANSITO": tipo, "VELOCIDADE_REGULAMENTAR": speed, "SENTIDO": "A-B",
            "SENTIDO_FISCALIZADO": single, "NUM_SERIE_ATUAL": "1", "COD_SECUNDARIA": "K", "GEOMETRIA": geom}


def rec_row(tipo="FIXO", speed="60 Km/h", sentido="SUBURBIO", lat="-8.0674", lon="-34.9278", ident="9111"):
    return {"tipo_equipamento": tipo, "numero_serie_fabricante": "R1", "identificacao_equipamento": ident,
            "sentido_fiscalizacao": sentido, "latitude": lat, "longitude": lon, "velocidade_fiscalizada": speed}


def ept_row(code="1", control="Fixo Controlador (Pardal)", situ="Ativo", sentido="NS", limit="60 km/h",
            lat="-30.05", lon="-51.14"):
    return {"IDLcMEV": code, "LATITUD": lat, "LONGITU": lon, "SENTIDO": sentido, "LIMITEK": limit,
            "CONTROL": control, "SITUACA": situ}


def run(module, rows, prefix):
    stats = module.new_stats()
    return module.convert(rows, bd.in_brazil, stats), stats


class PbhTest(unittest.TestCase):
    def test_given_speed_controller_when_convert_then_fixed_with_limit_in_belo_horizonte(self):
        radars, stats = run(pbh, [pbh_row()], "pbh")
        r = radars[0]
        self.assertEqual((r["type"], r["limit_light"], r["source"], r["uf"]), ("fixed", 50, "pbh", "MG"))
        self.assertTrue(-20.06 < r["lat"] < -19.77 and -44.10 < r["lon"] < -43.85)
        self.assertRegex(r["id"], r"^pbh-[0-9a-f]{10}$")
        self.assertEqual((r["direction"], r["bearing"], r["_single"]), ("both", None, True))
        self.assertEqual(stats["pbh_single_direction"], 1)

    def test_given_red_light_detector_when_convert_then_traffic_light(self):
        radars, _ = run(pbh, [pbh_row(tipo="Detector de Avanço de Semáforo")], "pbh")
        self.assertEqual(radars[0]["type"], "traffic_light")

    def test_given_other_detectors_when_convert_then_discarded_and_counted(self):
        rows = [pbh_row(tipo="Detector de Conversão-Retorno em local Proibido"),
                pbh_row(tipo="Detector de Invasão de Faixa de Exclusiva - MOVE")]
        radars, stats = run(pbh, rows, "pbh")
        self.assertEqual(radars, [])
        self.assertEqual(stats["pbh_discarded_not_speed_or_light"], 2)

    def test_given_typo_limit_260_when_convert_then_limit_null_and_counted(self):
        radars, stats = run(pbh, [pbh_row(speed="260")], "pbh")
        self.assertIsNone(radars[0]["limit_light"])
        self.assertEqual(stats["pbh_limit_null"], 1)

    def test_given_bad_geometry_when_convert_then_discarded_as_invalid_coordinates(self):
        radars, stats = run(pbh, [pbh_row(geom=""), pbh_row(geom="LINESTRING (1 2)")], "pbh")
        self.assertEqual((radars, stats["pbh_discarded_invalid_coordinates"]), ([], 2))

    def test_given_coordinate_that_projects_outside_brazil_when_convert_then_discarded(self):
        radars, stats = run(pbh, [pbh_row(geom="POINT (500000 1000000)")], "pbh")
        self.assertEqual((radars, stats["pbh_discarded_out_of_brazil"]), ([], 1))

    def test_given_missing_column_when_validate_then_error(self):
        with self.assertRaises(ValueError):
            pbh.validate_header(["ID_FISCALIZACAO_ELETRONICA"])

    @unittest.skipUnless(os.path.exists(PBH_CSV), "snapshot ausente")
    def test_given_real_snapshot_when_convert_then_all_points_in_belo_horizonte(self):
        with open(PBH_CSV, encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh, delimiter=";")
            pbh.validate_header(reader.fieldnames)
            rows = list(reader)
        radars, stats = run(pbh, rows, "pbh")
        self.assertEqual(stats["pbh_rows"], 473)
        self.assertEqual(len(radars) + stats["pbh_discarded_not_speed_or_light"], 473)
        self.assertGreater(len(radars), 400)
        for r in radars:
            self.assertTrue(-20.06 < r["lat"] < -19.77 and -44.10 < r["lon"] < -43.85, r)


class RecifeTest(unittest.TestCase):
    def test_given_fixed_with_speed_when_convert_then_fixed_in_pernambuco(self):
        radars, _ = run(rec, [rec_row(speed="40 km/h e 60 Km/h")], "recife")
        r = radars[0]
        self.assertEqual((r["type"], r["limit_light"], r["limit_heavy"], r["uf"], r["source"]),
                         ("fixed", 60, 40, "PE", "recife"))
        self.assertRegex(r["id"], r"^recife-[0-9a-f]{10}$")

    def test_given_two_way_or_unknown_sentido_when_convert_then_not_single(self):
        radars, _ = run(rec, [rec_row(sentido="DOIS SENTIDOS"), rec_row(sentido="-", ident="2"),
                              rec_row(sentido="CENTRO", ident="3")], "recife")
        self.assertEqual([r["_single"] for r in radars], [False, False, True])

    def test_given_mobile_or_no_speed_when_convert_then_discarded_and_counted(self):
        radars, stats = run(rec, [rec_row(tipo="MÓVEL"), rec_row(speed="", ident="2")], "recife")
        self.assertEqual(radars, [])
        self.assertEqual((stats["recife_discarded_not_fixed"], stats["recife_discarded_no_speed"]), (1, 1))

    def test_given_same_equipment_twice_with_other_direction_when_convert_then_ids_differ_by_data(self):
        a, _ = run(rec, [rec_row()], "recife")
        b, _ = run(rec, [rec_row(lat="-8.1")], "recife")
        self.assertNotEqual(a[0]["id"], b[0]["id"])

    @unittest.skipUnless(os.path.exists(RECIFE_CSV), "snapshot ausente")
    def test_given_real_snapshot_when_convert_then_all_87_points_in_recife(self):
        with open(RECIFE_CSV, encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh, delimiter=";")
            rec.validate_header(reader.fieldnames)
            rows = list(reader)
        radars, stats = run(rec, rows, "recife")
        self.assertEqual((stats["recife_rows"], len(radars)), (87, 87))
        for r in radars:
            self.assertTrue(-8.2 < r["lat"] < -7.9 and -35.1 < r["lon"] < -34.8, r)


class EptcTest(unittest.TestCase):
    def test_given_control_types_when_classify_then_fixed_speed_bump_traffic_light_portable(self):
        self.assertEqual([ept.classify(t) for t in (
            "Fixo Controlador (Pardal)", "Fixo Redutor (Lombada)", "DAS (Caetano)", "Medidor Portatil (Radar)",
            "Outro")], ["fixed", "speed_bump", "traffic_light", "portable", None])

    def test_given_active_pardal_when_convert_then_fixed_in_rio_grande_do_sul(self):
        radars, _ = run(ept, [ept_row(limit="40km/h_60km/h")], "eptc")
        r = radars[0]
        self.assertEqual((r["type"], r["limit_light"], r["limit_heavy"], r["uf"], r["_single"]),
                         ("fixed", 60, 40, "RS", True))
        self.assertRegex(r["id"], r"^eptc-[0-9a-f]{10}$")

    def test_given_portable_inactive_or_unknown_when_convert_then_discarded_and_counted(self):
        rows = [ept_row(control="Medidor Portatil (Radar)"), ept_row(situ="Inativo", code="2"),
                ept_row(control="Sei la", code="3")]
        radars, stats = run(ept, rows, "eptc")
        self.assertEqual(radars, [])
        self.assertEqual((stats["eptc_discarded_portable"], stats["eptc_discarded_inactive"],
                          stats["eptc_discarded_unknown_type"]), (1, 1, 1))

    def test_given_crossing_or_na_sentido_when_convert_then_not_single(self):
        radars, _ = run(ept, [ept_row(sentido="Cruzamento"), ept_row(sentido="N/A", code="2")], "eptc")
        self.assertEqual([r["_single"] for r in radars], [False, False])

    @unittest.skipUnless(os.path.exists(EPTC_DBF), "snapshot ausente")
    def test_given_real_dbf_when_read_then_154_rows_and_101_radars(self):
        rows = ept.read_dbf(EPTC_DBF)
        radars, stats = run(ept, rows, "eptc")
        self.assertEqual((len(rows), len(radars), stats["eptc_discarded_portable"]), (154, 101, 53))
        for r in radars:
            self.assertTrue(-30.3 < r["lat"] < -29.9 and -51.4 < r["lon"] < -51.0, r)

    def test_given_truncated_or_wrong_dbf_when_read_then_error(self):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".dbf") as f:
            f.write(b"\x03" * 10)
            f.flush()
            with self.assertRaises(ValueError):
                ept.read_dbf(f.name)


if __name__ == "__main__":
    unittest.main()
