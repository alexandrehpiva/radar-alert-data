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



from datetime import datetime, timezone  # noqa: E402


def content_manifest(count, content, sha="s", generated_at="2026-12-10T12:00:00Z"):
    return {"count": count, "sha256": sha, "content_sha256": content, "generated_at": generated_at}


class ContentHashTest(unittest.TestCase):
    NOW = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)

    def test_given_same_content_but_other_bytes_within_30_days_when_deciding_then_skip(self):
        new = content_manifest(1200, "c", sha="new")
        old = content_manifest(1200, "c", sha="old")
        self.assertEqual(should_publish.decide(new, old, self.NOW)[0], "skip")

    def test_given_same_content_and_previous_older_than_30_days_when_deciding_then_publish_to_renew_validity(self):
        new = content_manifest(1200, "c", sha="new")
        old = content_manifest(1200, "c", sha="old", generated_at="2026-10-01T00:00:00Z")
        action, reason = should_publish.decide(new, old, self.NOW)
        self.assertEqual(action, "publish")
        self.assertIn("validade", reason)

    def test_given_changed_content_when_deciding_then_publish(self):
        new = content_manifest(1210, "c2")
        old = content_manifest(1200, "c1")
        self.assertEqual(should_publish.decide(new, old, self.NOW)[0], "publish")

    def test_given_previous_without_content_hash_when_deciding_then_falls_back_to_file_hash(self):
        new = content_manifest(1200, "c", sha="a")
        self.assertEqual(should_publish.decide(new, {"count": 1200, "sha256": "a"}, self.NOW)[0], "skip")
        self.assertEqual(should_publish.decide(new, {"count": 1200, "sha256": "b"}, self.NOW)[0], "publish")

    def test_given_drop_over_twenty_percent_with_content_hash_when_deciding_then_still_abort(self):
        new = content_manifest(1000, "c2")
        old = content_manifest(1400, "c1")
        self.assertEqual(should_publish.decide(new, old, self.NOW)[0], "abort")


if __name__ == "__main__":
    unittest.main()
