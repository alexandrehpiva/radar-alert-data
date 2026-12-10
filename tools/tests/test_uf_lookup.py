import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import uf_lookup  # noqa: E402

SQUARE = {"features": [
    {"properties": {"codarea": "35"}, "geometry": {"type": "Polygon", "coordinates": [
        [[-50, -25], [-44, -25], [-44, -20], [-50, -20], [-50, -25]],
        [[-47, -23], [-46, -23], [-46, -22], [-47, -22], [-47, -23]]]}},
    {"properties": {"codarea": "33"}, "geometry": {"type": "MultiPolygon", "coordinates": [
        [[[-44, -23], [-40, -23], [-40, -21], [-44, -21], [-44, -23]]]]}},
]}


class SyntheticTest(unittest.TestCase):
    def setUp(self):
        self.lookup = uf_lookup.UfLookup(SQUARE)

    def test_given_point_inside_polygon_when_lookup_then_uf(self):
        self.assertEqual(self.lookup.uf_of(-24, -48), "SP")
        self.assertEqual(self.lookup.uf_of(-22, -42), "RJ")

    def test_given_point_inside_a_hole_when_lookup_then_none(self):
        self.assertIsNone(self.lookup.uf_of(-22.5, -46.5))

    def test_given_point_outside_every_polygon_when_lookup_then_none(self):
        self.assertIsNone(self.lookup.uf_of(-10, -40))


@unittest.skipUnless(os.path.exists(uf_lookup.DEFAULT_PATH), "malha do IBGE ausente: rode tools/fetch_ibge.py")
class RealMeshTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lookup = uf_lookup.UfLookup.load()

    def test_given_known_cities_when_lookup_then_their_uf(self):
        cases = {"Sao Paulo": (-23.5845, -46.683, "SP"), "Belo Horizonte": (-19.92, -43.94, "MG"),
                 "Recife": (-8.06, -34.9, "PE"), "Porto Alegre": (-30.03, -51.2, "RS"),
                 "Brasilia": (-15.79, -47.88, "DF"), "Manaus": (-3.12, -60.02, "AM"),
                 "Curitiba": (-25.43, -49.27, "PR"), "Salvador": (-12.97, -38.5, "BA")}
        for name, (lat, lon, uf) in cases.items():
            self.assertEqual(self.lookup.uf_of(lat, lon), uf, name)

    def test_given_point_in_the_ocean_when_lookup_then_none(self):
        self.assertIsNone(self.lookup.uf_of(-25.0, -40.0))

    def test_given_mesh_when_list_then_27_federative_units(self):
        self.assertEqual(len(uf_lookup.UFS), 27)
        self.assertEqual(len(self.lookup.areas), 27)


if __name__ == "__main__":
    unittest.main()
