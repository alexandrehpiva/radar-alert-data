import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import osm_coverage as cov  # noqa: E402
import uf_lookup  # noqa: E402

if not os.path.exists(uf_lookup.DEFAULT_PATH):
    # A malha nao e versionada: baixe com tools/fetch_ibge.py (o workflow faz isso antes dos testes).
    raise unittest.SkipTest("malha do IBGE ausente: rode tools/fetch_ibge.py")
LOOKUP = uf_lookup.UfLookup.load()


def way(highway, coords, **tags):
    props = {"highway": highway}
    props.update(tags)
    return {"properties": props, "geometry": {"type": "LineString", "coordinates": coords}}


# ~1,11 km de norte a sul em Sao Paulo (lon, lat).
SP_KM = [[-46.63, -23.550], [-46.63, -23.560]]
PR_KM = [[-49.27, -25.430], [-49.27, -25.440]]


class ClassifyTest(unittest.TestCase):
    def test_given_links_when_class_then_parent_class(self):
        self.assertEqual([cov.way_class(h) for h in ("motorway_link", "primary_link", "residential", "service", None)],
                         ["motorway", "primary", "residential", None, None])

    def test_given_maxspeed_values_when_status_then_explicit_implicit_or_none(self):
        self.assertEqual(cov.speed_status({"maxspeed": "60"}), "explicit")
        self.assertEqual(cov.speed_status({"maxspeed:forward": "80 km/h"}), "explicit")
        self.assertEqual(cov.speed_status({"maxspeed": "BR:urban"}), "tagged_implicit")
        self.assertEqual(cov.speed_status({"maxspeed": "signals"}), "none")
        self.assertEqual(cov.speed_status({}), "none")

    def test_given_enforcement_tags_when_check_then_camera_only_for_speed_or_light(self):
        self.assertTrue(cov.is_camera({"highway": "speed_camera"}))
        self.assertTrue(cov.is_camera({"enforcement": "maxspeed"}))
        self.assertTrue(cov.is_camera({"enforcement": "traffic_signals;maxspeed"}))
        self.assertFalse(cov.is_camera({"enforcement": "access"}))

    def test_given_one_degree_of_latitude_when_length_then_about_111_km(self):
        self.assertAlmostEqual(cov.length_km([[-46.0, -23.0], [-46.0, -24.0]]), 111.32, places=1)


class AggregateTest(unittest.TestCase):
    def test_given_ways_in_two_ufs_when_aggregate_then_km_and_percentage_per_uf_and_class(self):
        stats = cov.Stats()
        cov.consume_ways([way("primary", SP_KM, maxspeed="60"), way("primary", SP_KM),
                          way("residential", SP_KM), way("primary", PR_KM, maxspeed="BR:urban")],
                         LOOKUP, None, stats)
        out = stats.summary()
        sp = out["SP"]["classes"]["primary"]
        self.assertEqual((sp["ways"], sp["pct_explicit"]), (2, 50.0))
        self.assertAlmostEqual(sp["km"], 2.2, delta=0.1)
        self.assertEqual(out["SP"]["classes"]["residential"]["pct_explicit"], 0.0)
        self.assertEqual(out["PR"]["classes"]["primary"]["tagged_implicit"], out["PR"]["classes"]["primary"]["km"])
        self.assertAlmostEqual(out["SP"]["pct_explicit"], 100 * sp["explicit"] / out["SP"]["km"], places=1)

    def test_given_region_filter_when_aggregate_then_ways_of_other_ufs_are_left_to_their_own_extract(self):
        stats = cov.Stats()
        cov.consume_ways([way("primary", SP_KM), way("primary", PR_KM)], LOOKUP, cov.REGION_UFS["sul"], stats)
        self.assertEqual(sorted(stats.summary()), ["PR"])

    def test_given_way_outside_brazil_or_unusable_when_aggregate_then_ignored(self):
        stats = cov.Stats()
        cov.consume_ways([way("primary", [[-58.4, -34.6], [-58.4, -34.7]]), way("service", SP_KM),
                          way("primary", [[-46.63, -23.55]])], LOOKUP, None, stats)
        self.assertEqual(stats.summary(), {})

    def test_given_camera_points_when_aggregate_then_counted_per_uf(self):
        stats = cov.Stats()
        points = [{"properties": {"highway": "speed_camera"}, "geometry": {"coordinates": [-46.63, -23.55]}},
                  {"properties": {"enforcement": "maxspeed"}, "geometry": {"coordinates": [-49.27, -25.43]}},
                  {"properties": {"highway": "bus_stop"}, "geometry": {"coordinates": [-46.63, -23.55]}}]
        cov.consume_cameras(points, LOOKUP, None, stats)
        self.assertEqual(stats.cameras, {"SP": 1, "PR": 1})

    def test_given_extract_names_when_region_of_then_region_or_none(self):
        self.assertEqual(cov.region_of("/x/norte.osm.pbf"), "norte")
        self.assertEqual(cov.region_of("centro-oeste-latest.osm.pbf"), "centro-oeste")
        self.assertIsNone(cov.region_of("brazil.osm.pbf"))

    def test_given_regions_when_union_then_all_27_ufs_exactly_once(self):
        all_ufs = [u for ufs in cov.REGION_UFS.values() for u in ufs]
        self.assertEqual(sorted(all_ufs), list(uf_lookup.UFS))


if __name__ == "__main__":
    unittest.main()
