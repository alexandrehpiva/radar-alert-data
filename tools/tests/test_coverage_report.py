import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import coverage_report as cr  # noqa: E402

RADARS = [{"source": "antt", "uf": "PR"}, {"source": "antt", "uf": "PR"}, {"source": "dersp", "uf": "SP"},
          {"source": "pbh", "uf": "MG"}, {"source": "recife", "uf": "PE"}, {"source": "osm", "uf": "SP"},
          {"source": "osm", "uf": None}]


class CountTest(unittest.TestCase):
    def test_given_radars_when_count_then_per_uf_and_source_with_municipal_grouped(self):
        counts = cr.count_by_uf(RADARS)
        self.assertEqual((counts["PR"]["antt"], counts["PR"]["total"]), (2, 2))
        self.assertEqual((counts["SP"]["dersp"], counts["SP"]["osm"], counts["SP"]["total"]), (1, 1, 2))
        self.assertEqual((counts["MG"]["municipal"], counts["PE"]["municipal"]), (1, 1))
        self.assertEqual(counts[None]["osm"], 1)

    def test_given_counts_when_render_then_27_rows_unassigned_row_and_correct_totals(self):
        table = cr.radars_table(cr.count_by_uf(RADARS))
        lines = table.splitlines()
        self.assertEqual(len(lines), 2 + 27 + 1 + 1)
        self.assertIn("| PR | 2 | 0 | 0 | 0 | 0 | 2 |", lines)
        self.assertIn("| sem UF | 0 | 0 | 0 | 0 | 1 | 1 |", lines)
        self.assertTrue(lines[-1].startswith("| **Brasil** | **2** | **1** | **0** | **2** | **2** | **7** |"))


class MaxspeedTest(unittest.TestCase):
    def test_given_coverage_when_render_then_missing_ufs_are_marked_not_available(self):
        coverage = {"AC": {"cameras": 0, "km": 15903.7, "pct_explicit": 7.4,
                           "classes": {"primary": {"pct_explicit": 12.5}}}}
        lines = cr.maxspeed_table(coverage).splitlines()
        self.assertEqual(len(lines), 2 + 27)
        ac = next(line for line in lines if line.startswith("| AC |"))
        self.assertIn("| 15904 | 0 | 7.4 | -", ac)
        self.assertIn("12.5", ac)
        self.assertTrue(next(line for line in lines if line.startswith("| SP |")).count("n/d") >= 9)


if __name__ == "__main__":
    unittest.main()
