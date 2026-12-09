import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import should_publish  # noqa: E402


def manifest(count, sha="a"):
    return {"count": count, "sha256": sha}


class DecideTest(unittest.TestCase):
    def test_given_no_previous_release_when_deciding_then_publish(self):
        self.assertEqual(should_publish.decide(manifest(1159), None)[0], "publish")

    def test_given_same_hash_when_deciding_then_skip(self):
        self.assertEqual(should_publish.decide(manifest(1159, "x"), manifest(1159, "x"))[0], "skip")

    def test_given_changed_hash_when_deciding_then_publish(self):
        self.assertEqual(should_publish.decide(manifest(1200, "y"), manifest(1159, "x"))[0], "publish")

    def test_given_tiny_base_when_deciding_then_abort(self):
        self.assertEqual(should_publish.decide(manifest(12, "y"), manifest(1159, "x"))[0], "abort")

    def test_given_drop_over_twenty_percent_when_deciding_then_abort(self):
        self.assertEqual(should_publish.decide(manifest(1000, "y"), manifest(1400, "x"))[0], "abort")

    def test_given_small_drop_when_deciding_then_publish(self):
        self.assertEqual(should_publish.decide(manifest(1100, "y"), manifest(1159, "x"))[0], "publish")


if __name__ == "__main__":
    unittest.main()
