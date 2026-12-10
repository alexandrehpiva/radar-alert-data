import io
import os
import sys
import tempfile
import unittest
import zipfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build_dataset as bd  # noqa: E402
import dersp_radars as der  # noqa: E402
import fetch_dersp  # noqa: E402

REAL_XLSX = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "dersp-radares-2026-08.xlsx")
COLUMNS = ["Tipo", "Código", "Rodovia", "Tipo da Rodovia", "Km", "Faixas", "Município",
           "Marca/Modelo", "Operadora", "Início Operação", "Cancelamento", "Coordenadas"]
LETTERS = "ABCDEFGHIJKL"


def drow(tipo="CEV", code="CEV250003", road="SP 008", km="96.86", faixas="N-1, S-1",
         city="BRAGANCA PAULISTA", cancel="", coords="-22.910293, -46.546438"):
    return [tipo, code, road, "Eixo", km, faixas, city, "Splice/SPL-MFS1", "Lote 01", "45854", cancel, coords]


def write_xlsx(path, rows, header=COLUMNS):
    """Planilha minima com strings compartilhadas, como a do DER-SP; celula vazia vira <c> sem <v>."""
    strings = []

    def cell(ref, value):
        if value == "":
            return '<c r="%s"/>' % ref
        if value not in strings:
            strings.append(value)
        return '<c r="%s" t="s"><v>%d</v></c>' % (ref, strings.index(value))

    sheet = []
    for n, values in enumerate([header] + rows, start=1):
        sheet.append('<row r="%d">%s</row>' % (n, "".join(cell("%s%d" % (LETTERS[i], n), v)
                                                           for i, v in enumerate(values))))
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml",
                   '<worksheet xmlns="%s"><sheetData>%s</sheetData></worksheet>' % (ns, "".join(sheet)))
        z.writestr("xl/sharedStrings.xml", '<sst xmlns="%s">%s</sst>' % (
            ns, "".join("<si><t>%s</t></si>" % escape(s) for s in strings)))


def convert(rows):
    stats = der.new_stats()
    return der.convert(rows, bd.in_brazil, stats), stats


class XlsxTest(unittest.TestCase):
    def test_given_minimal_xlsx_when_read_then_rows_keyed_by_header_with_blanks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "r.xlsx")
            write_xlsx(path, [drow(), [""] * 12])
            rows = der.read_xlsx(path)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["Código"], "CEV250003")
        self.assertEqual(rows[0]["Coordenadas"], "-22.910293, -46.546438")
        self.assertEqual(rows[1].get("Código", ""), "")

    def test_given_header_without_required_column_when_read_then_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "r.xlsx")
            write_xlsx(path, [], header=["Tipo", "Código"])
            with self.assertRaises(ValueError):
                der.read_xlsx(path)


class ConvertTest(unittest.TestCase):
    def test_given_speed_controller_row_when_convert_then_schema_and_km(self):
        radars, st = convert([{"Tipo": "CEV", "Código": "CEV250003", "Rodovia": "SP 008",
                               "Km": "96.86", "Faixas": "N-1, S-1", "Coordenadas": "-22.910293, -46.546438"}])
        r = radars[0]
        self.assertEqual({k: v for k, v in r.items() if k != "id"},
                         {"lat": -22.910293, "lon": -46.546438, "type": "fixed", "direction": "both",
                          "bearing": None, "limit_light": None, "limit_heavy": None, "source": "dersp",
                          "highway": "SP 008", "km": 96.86, "uf": "SP", "_single": False})
        self.assertRegex(r["id"], r"^dersp-[0-9a-f]{10}$")

    def test_given_type_prefixes_when_classify_then_controller_fixed_reducer_speed_bump(self):
        self.assertEqual([der.classify(t) for t in ("CEV", "CEC", "REV", "REC", "XYZ", "")],
                         ["fixed", "fixed", "speed_bump", "speed_bump", None, None])

    def test_given_faixas_when_check_then_single_only_for_one_cardinal_point(self):
        self.assertTrue(der.single_direction("S-1, S-2, S-3"))
        self.assertTrue(der.single_direction("O-1"))
        self.assertFalse(der.single_direction("N-1, S-1"))
        self.assertFalse(der.single_direction("N-1, L-1"))
        self.assertFalse(der.single_direction(""))

    def test_given_blank_cancelled_unknown_and_bad_rows_when_convert_then_each_counted(self):
        keys = ["Tipo", "Código", "Rodovia", "Km", "Faixas", "Cancelamento", "Coordenadas"]

        def d(*values):
            return dict(zip(keys, values))
        rows = [d("", "", "", "", "", "", ""),
                d("CEV", "A1", "SP 1", "1", "N-1", "2026-01-01", "-23.0, -47.0"),
                d("ZZZ", "A2", "SP 1", "1", "N-1", "", "-23.0, -47.0"),
                d("CEV", "A3", "SP 1", "1", "N-1", "", "sem coordenada"),
                d("CEV", "A4", "SP 1", "1", "N-1", "", "48.85, 2.35"),
                d("CEV", "A5", "SP 1", "x", "N-1", "", "-23.0, -47.0")]
        radars, st = convert(rows)
        self.assertEqual([r["km"] for r in radars], [None])
        self.assertEqual((st["dersp_discarded_empty"], st["dersp_discarded_cancelled"],
                          st["dersp_discarded_unknown_type"], st["dersp_discarded_invalid_coordinates"],
                          st["dersp_discarded_out_of_brazil"]), (1, 1, 1, 1, 1))


@unittest.skipUnless(os.path.exists(REAL_XLSX), "snapshot do DER-SP ausente (data/ e ignorado pelo git)")
class RealFileTest(unittest.TestCase):
    def test_given_real_2026_08_xlsx_when_convert_then_1173_radars_unique_ids_no_limit(self):
        rows = der.read_xlsx(REAL_XLSX)
        radars, st = convert(rows)
        self.assertEqual(st["dersp_discarded_empty"], 115)
        # 3 linhas da fonte tem longitude sem sinal ou truncada (ex.: "48.459841"): descartadas, nao "consertadas".
        self.assertEqual(st["dersp_discarded_out_of_brazil"], 3)
        self.assertEqual(len(radars), 1173)
        self.assertEqual(len({r["id"] for r in radars}), 1173)
        self.assertTrue(all(r["limit_light"] is None for r in radars))
        self.assertEqual({r["type"] for r in radars}, {"fixed", "speed_bump"})


class FetchTest(unittest.TestCase):
    def test_given_resources_when_pick_then_xlsx(self):
        pkg = {"success": True, "result": {"resources": [
            {"format": "LINK", "url": "page"}, {"format": "XLSX", "url": "file"}]}}
        self.assertEqual(fetch_dersp.pick_xlsx(pkg)["url"], "file")

    def test_given_no_xlsx_when_pick_then_fails(self):
        with self.assertRaises(ValueError):
            fetch_dersp.pick_xlsx({"success": True, "result": {"resources": [{"format": "LINK"}]}})

    @unittest.skipUnless(os.path.exists(REAL_XLSX), "snapshot do DER-SP ausente (data/ e ignorado pelo git)")
    def test_given_real_xlsx_when_validate_then_counts_radars(self):
        self.assertEqual(fetch_dersp.validate(REAL_XLSX), 1176)

    def test_given_too_few_radars_when_validate_then_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "r.xlsx")
            write_xlsx(path, [drow()])
            with self.assertRaises(ValueError):
                fetch_dersp.validate(path)


if __name__ == "__main__":
    unittest.main()
