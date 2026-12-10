import hashlib
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build_dataset as bd  # noqa: E402

REAL_CSV = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "antt-radares-2026-10.csv")
HEADER = ("concessionaria;ano_do_pnv_snv;tipo_de_radar;rodovia;uf;km_m;Municipio;"
          "tipo_de_pista;sentido;situacao;data_da_inativacao;latitude;longitude;"
          "velocidade_leve;velocidade_pesado")
KM_DEG_LAT = 111.19  # km por grau de latitude (esfera do pipeline)


def fmt(x):
    return ("%.6f" % x).replace(".", ",")


def row(km, lat, lon, sentido="Crescente", rodovia="BR-999", uf="RJ", conc="CONC"):
    return ";".join([conc, "2019", "Controlador", rodovia, uf, ("%.3f" % km).replace(".", ","),
                     "X", "Principal", sentido, "Ativo", "", fmt(lat), fmt(lon), "60", "80"])


def road(axis, kms, sentido="Crescente", scale=1.0, **kw):
    """Rodovia reta: km cresce para o norte ('ns') ou para o leste ('ew')."""
    out = []
    for km in kms:
        d = km * scale / KM_DEG_LAT
        out.append(row(km, -20.0 + d, -42.0, sentido, **kw) if axis == "ns"
                   else row(km, -20.0, -42.0 + d, sentido, **kw))
    return out


def build_lines(lines):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "in.csv")
        with open(path, "w", encoding="iso-8859-1", newline="") as fh:
            fh.write(HEADER + "\r\n" + "\r\n".join(lines) + "\r\n")
        return bd.build(bd.read_rows(path))


def circ_diff(a, b):
    return abs((a - b + 180) % 360 - 180)


class BearingTest(unittest.TestCase):
    def test_north_south_road_increasing_points_north(self):
        radars, st = build_lines(road("ns", [10, 12, 14]))
        self.assertEqual(st["bearing_estimated"], 3)
        for r in radars:
            self.assertLessEqual(circ_diff(r["bearing"], 0.0), 1.0)

    def test_east_west_road_increasing_points_east(self):
        radars, _ = build_lines(road("ew", [10, 12, 14]))
        for r in radars:
            self.assertLessEqual(circ_diff(r["bearing"], 90.0), 1.0)

    def test_decreasing_adds_180(self):
        radars, _ = build_lines(road("ns", [10, 12, 14], sentido="Decrescente"))
        for r in radars:
            self.assertLessEqual(circ_diff(r["bearing"], 180.0), 1.0)
        radars, _ = build_lines(road("ew", [10, 12, 14], sentido="Decrescente"))
        for r in radars:
            self.assertLessEqual(circ_diff(r["bearing"], 270.0), 1.0)

    def test_single_side_neighbor_is_enough_at_the_ends(self):
        radars, _ = build_lines(road("ns", [10, 12]))
        self.assertEqual([r["bearing"] is not None for r in radars], [True, True])

    def test_neighbor_farther_than_8km_gives_null(self):
        radars, st = build_lines(road("ns", [10, 19]))
        self.assertTrue(all(r["bearing"] is None for r in radars))
        self.assertEqual(st["bearing_null_reasons"]["no_neighbor_within_8km"], 2)

    def test_incoherent_geodesic_ratio_gives_null(self):
        # 2 km de diferenca de km mas ~5 km no chao (razao 2,5)
        lines = [row(10, -20.0, -42.0), row(12, -20.0 + 5 / KM_DEG_LAT, -42.0)]
        radars, st = build_lines(lines)
        self.assertTrue(all(r["bearing"] is None for r in radars))
        self.assertEqual(st["bearing_null_reasons"]["incoherent_geodesic_ratio"], 2)
        # razao 0,3 (trecho com km "esticado") tambem e rejeitada
        radars, _ = build_lines(road("ns", [10, 12], scale=0.3))
        self.assertTrue(all(r["bearing"] is None for r in radars))

    def test_both_direction_is_always_null_and_still_serves_as_neighbor(self):
        lines = road("ns", [10], sentido="Crescente") + road("ns", [12], sentido="Crescente/Decrescente")
        radars, st = build_lines(lines)
        by_dir = {r["direction"]: r["bearing"] for r in radars}
        self.assertIsNone(by_dir["both"])
        self.assertLessEqual(circ_diff(by_dir["increasing"], 0.0), 1.0)
        self.assertEqual(st["bearing_null_reasons"]["both_direction"], 1)

    def test_different_uf_or_concessionaire_are_not_mixed(self):
        lines = road("ns", [10], uf="RJ") + road("ns", [12], uf="SP")
        radars, _ = build_lines(lines)
        self.assertTrue(all(r["bearing"] is None for r in radars))
        lines = road("ns", [10], conc="A") + road("ns", [12], conc="B")
        radars, _ = build_lines(lines)
        self.assertTrue(all(r["bearing"] is None for r in radars))

    def test_opposite_direction_radar_at_same_km_is_not_used_as_neighbor(self):
        lines = [row(10, -20.0, -42.0, "Crescente"), row(10, -20.0 + 0.0003, -42.0003, "Decrescente")]
        radars, _ = build_lines(lines)
        self.assertTrue(all(r["bearing"] is None for r in radars))

    def test_determinism_and_stable_hash(self):
        lines = road("ns", [10, 12, 14]) + road("ew", [30, 31], sentido="Decrescente", rodovia="BR-998")
        a, _ = build_lines(lines)
        b, _ = build_lines(list(reversed(lines)))
        self.assertEqual(bd.serialize(a), bd.serialize(b))
        self.assertEqual(hashlib.sha256(bd.serialize(a)).hexdigest(),
                         hashlib.sha256(bd.serialize(b)).hexdigest())

    def test_output_keeps_field_format_without_internal_keys(self):
        radars, _ = build_lines(road("ns", [10, 12]))
        self.assertEqual(list(radars[0]), ["id", "lat", "lon", "type", "direction", "bearing",
                                           "limit_light", "limit_heavy", "source", "highway", "km",
                                           "uf", "confidence", "bearing_source"])
        self.assertTrue(0.0 <= radars[0]["bearing"] < 360.0)

    def test_id_does_not_depend_on_bearing(self):
        radars, _ = build_lines(road("ns", [10, 12]))
        for r in radars:
            self.assertEqual(r["id"], bd.make_id(r))

    @unittest.skipUnless(os.path.exists(REAL_CSV), "snapshot da ANTT ausente (data/ e ignorado pelo git)")
    def test_real_csv_majority_of_directional_radars_get_bearing(self):
        radars, st = bd.build(bd.read_rows(REAL_CSV))
        directional = [r for r in radars if r["direction"] != "both"]
        with_bearing = [r for r in directional if r["bearing"] is not None]
        self.assertGreater(len(with_bearing), 0.5 * len(directional))
        self.assertEqual(st["bearing_estimated"], len(with_bearing))
        self.assertEqual(st["bearing_estimated"] + st["bearing_null_total"], len(radars))
        self.assertTrue(all(0.0 <= r["bearing"] < 360.0 for r in with_bearing))
        self.assertTrue(all(r["bearing"] is None for r in radars if r["direction"] == "both"))


if __name__ == "__main__":
    unittest.main()
