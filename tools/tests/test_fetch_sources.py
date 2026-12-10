import io
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fetch_eptc  # noqa: E402
import fetch_ibge  # noqa: E402
import fetch_osm  # noqa: E402
import fetch_pbh  # noqa: E402
import fetch_recife  # noqa: E402
import fetch_util  # noqa: E402


def resource(name, last_modified, fmt="CSV", url=None):
    return {"name": name, "format": fmt, "last_modified": last_modified, "url": url or "https://x/" + name}


class PbhPickTest(unittest.TestCase):
    def test_given_monthly_resources_when_pick_then_latest_csv_and_not_the_pdf_dictionary(self):
        package = {"success": True, "result": {"resources": [
            resource("20261001_fiscalizacao_eletronica", "2026-10-15T03:00:00"),
            resource("20261103_fiscalizacao_eletronica", "2026-11-15T03:00:00"),
            resource("fiscalizacao_eletronica", "2026-12-01T00:00:00", fmt="PDF")]}}
        self.assertEqual(fetch_pbh.pick_latest_csv(package)["name"], "20261103_fiscalizacao_eletronica")

    def test_given_no_csv_when_pick_then_error(self):
        with self.assertRaises(ValueError):
            fetch_pbh.pick_latest_csv({"success": True, "result": {"resources": []}})

    def test_given_api_failure_when_pick_then_error(self):
        with self.assertRaises(ValueError):
            fetch_pbh.pick_latest_csv({"success": False})

    def test_given_csv_with_wrong_header_or_few_rows_when_validate_then_error(self):
        with self.assertRaises(ValueError):
            fetch_pbh.validate(b"a;b\n1;2\n")
        header = "ID_FISCALIZACAO_ELETRONICA;DESC_TIPO_CONTROLADOR_TRANSITO;VELOCIDADE_REGULAMENTAR;SENTIDO_FISCALIZADO;GEOMETRIA\n"
        with self.assertRaises(ValueError):
            fetch_pbh.validate((header + "1;a;b;c;d\n").encode())


class RecifePickTest(unittest.TestCase):
    def test_given_resources_when_pick_then_fiscalization_list_not_monitoring_nor_dictionary(self):
        package = {"success": True, "result": {"resources": [
            resource("Lista de Equipamentos de Monitoramento CTTU", "2026-03-02T14:00:00"),
            resource("Dicionário de dados dos Equipamentos de fiscalização de trânsito", "2026-03-02T14:00:01", "JSON"),
            resource("Lista de Equipamentos de fiscalização de trânsito", "2026-03-02T14:00:00")]}}
        self.assertEqual(fetch_recife.pick_csv(package)["name"], "Lista de Equipamentos de fiscalização de trânsito")

    def test_given_wrong_header_when_validate_then_error(self):
        with self.assertRaises(ValueError):
            fetch_recife.validate(b"a;b\n1;2\n")


class EptcExtractTest(unittest.TestCase):
    @staticmethod
    def nested(inner_name="Dados espaciais/_MEV_20261204.zip", dbf=b"DBFBYTES"):
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as z:
            z.writestr("MEV_20261204.dbf", dbf)
            z.writestr("MEV_20261204.shp", b"x")
        outer = io.BytesIO()
        with zipfile.ZipFile(outer, "w") as z:
            z.writestr(inner_name, inner.getvalue())
        return outer.getvalue()

    def test_given_nested_zip_when_extract_then_dbf_bytes(self):
        self.assertEqual(fetch_eptc.extract_dbf(self.nested()), ("MEV_20261204.dbf", b"DBFBYTES"))

    def test_given_zip_without_mev_when_extract_then_error(self):
        with self.assertRaises(ValueError):
            fetch_eptc.extract_dbf(self.nested(inner_name="outra/coisa.zip"))


class UtilTest(unittest.TestCase):
    def test_given_bytes_when_write_with_sidecar_then_checksum_file_has_source_and_license(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.csv")
            digest = fetch_util.write_with_sidecar(path, b"abc", fonte="https://x", licenca="cc-by")
            side = open(path + ".sha256", encoding="utf-8").read()
        self.assertEqual(digest, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        self.assertIn(digest + "  a.csv", side)
        self.assertIn("# fonte: https://x", side)
        self.assertIn("# licenca: cc-by", side)


class OsmUfTagTest(unittest.TestCase):
    def test_given_state_when_slim_then_nodes_carry_the_uf_and_ways_do_not(self):
        raw = [{"type": "node", "id": 1, "lat": -1.0, "lon": -50.0, "tags": {"highway": "speed_camera"}},
               {"type": "way", "id": 2, "nodes": [1], "geometry": [{"lat": 0, "lon": 0}], "tags": {"highway": "primary"}}]
        slim = fetch_osm.slim(raw, "PA")
        self.assertEqual(slim[0]["uf"], "PA")
        self.assertNotIn("uf", slim[1])

    def test_given_no_state_when_slim_then_no_uf_key(self):
        slim = fetch_osm.slim([{"type": "node", "id": 1, "lat": 0, "lon": 0, "tags": {}}])
        self.assertNotIn("uf", slim[0])


if __name__ == "__main__":
    unittest.main()


class IbgeValidateTest(unittest.TestCase):
    @staticmethod
    def mesh(codes, geometry="Polygon"):
        import json
        import uf_lookup
        codes = codes if codes is not None else list(uf_lookup.UF_BY_CODE)
        return json.dumps({"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"codarea": c}, "geometry": {"type": geometry, "coordinates": []}}
            for c in codes]}).encode()

    def test_given_all_27_ufs_when_validate_then_counts(self):
        self.assertEqual(fetch_ibge.validate(self.mesh(None)), 27)

    def test_given_missing_uf_or_unknown_code_or_bad_geometry_when_validate_then_error(self):
        import uf_lookup
        codes = list(uf_lookup.UF_BY_CODE)
        with self.assertRaises(ValueError):
            fetch_ibge.validate(self.mesh(codes[:-1]))
        with self.assertRaises(ValueError):
            fetch_ibge.validate(self.mesh(codes + ["99"]))
        with self.assertRaises(ValueError):
            fetch_ibge.validate(self.mesh(codes, geometry="Point"))
