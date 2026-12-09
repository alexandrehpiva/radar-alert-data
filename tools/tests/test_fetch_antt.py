import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import fetch_antt  # noqa: E402


def package(resources, success=True):
    return {"success": success, "result": {"resources": resources}}


class PickLatestCsvTest(unittest.TestCase):
    def test_given_several_csvs_when_picking_then_latest_modified_wins(self):
        pkg = package(
            [
                {"format": "CSV", "name": "Dados dos Radares", "url": "old", "last_modified": "2026-10-01T00:00:00"},
                {"format": "CSV", "name": "Dados dos Radares", "url": "new", "last_modified": "2026-11-03T00:00:00"},
                {"format": "JSON", "name": "Dados dos Radares", "url": "json", "last_modified": "2026-12-01T00:00:00"},
                {"format": "PDF", "name": "Dicionário de Dados - Dados dos Radares", "url": "pdf"},
            ]
        )
        self.assertEqual(fetch_antt.pick_latest_csv(pkg)["url"], "new")

    def test_given_no_csv_when_picking_then_it_fails_loudly(self):
        with self.assertRaises(ValueError):
            fetch_antt.pick_latest_csv(package([{"format": "PDF", "name": "x", "url": "y"}]))

    def test_given_unsuccessful_response_when_picking_then_it_fails(self):
        with self.assertRaises(ValueError):
            fetch_antt.pick_latest_csv(package([], success=False))


class HeaderTest(unittest.TestCase):
    def test_given_expected_header_when_checking_then_passes(self):
        head = "concessionaria;tipo_de_radar;rodovia;uf;sentido;situacao;latitude;longitude\n1;2".encode("iso-8859-1")
        fetch_antt.check_header(head)

    def test_given_missing_columns_when_checking_then_fails(self):
        with self.assertRaises(ValueError):
            fetch_antt.check_header(b"a;b;c\n1;2;3")


if __name__ == "__main__":
    unittest.main()
