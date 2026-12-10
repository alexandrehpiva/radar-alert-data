import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import projection  # noqa: E402

UTM23S = projection.utm_params(23, south=True)


def meridian_arc_m(lat_deg):
    """Arco de meridiano do equador ate a latitude (integral numerica de Simpson; independente da serie)."""
    a, f = projection.WGS84_A, projection.WGS84_F
    e2 = f * (2 - f)
    steps = 2000
    phi = math.radians(abs(lat_deg))
    h = phi / steps
    total = 0.0
    for i in range(steps + 1):
        p = i * h
        radius = a * (1 - e2) / (1 - e2 * math.sin(p) ** 2) ** 1.5
        total += radius * (1 if i in (0, steps) else (4 if i % 2 else 2))
    return total * h / 3.0


class UtmTest(unittest.TestCase):
    def test_given_utm_zone_23_when_get_params_then_central_meridian_is_minus_45(self):
        self.assertEqual(UTM23S, {"k0": 0.9996, "lon0": -45.0, "fe": 500000.0, "fn": 10000000.0})

    def test_given_point_on_central_meridian_when_inverse_then_longitude_is_the_meridian_and_latitude_matches_arc(self):
        northing = 10000000.0 - 0.9996 * meridian_arc_m(20.0)
        lat, lon = projection.to_latlon(500000.0, northing, UTM23S)
        self.assertAlmostEqual(lon, -45.0, places=9)
        self.assertAlmostEqual(lat, -20.0, places=6)

    def test_given_points_in_brazil_when_forward_then_inverse_then_round_trip_is_sub_millimetre(self):
        for lat, lon in ((-19.92, -43.94), (-23.55, -46.63), (-30.03, -51.2), (-15.79, -47.88), (-23.0, -42.0)):
            params = projection.utm_params(23 if lon > -48 else 22)
            x, y = projection.from_latlon(lat, lon, params)
            back = projection.to_latlon(x, y, params)
            self.assertAlmostEqual(back[0], lat, places=8)
            self.assertAlmostEqual(back[1], lon, places=8)

    def test_given_bhtrans_coordinate_when_inverse_then_lands_inside_belo_horizonte(self):
        lat, lon = projection.to_latlon(605314.40, 7799154.22, UTM23S)
        self.assertTrue(-20.06 < lat < -19.77 and -44.10 < lon < -43.85, (lat, lon))


if __name__ == "__main__":
    unittest.main()
