import unittest

from event_dedup import EventEnvelope, canonical_json, composite_key, content_key, fingerprint


class IdentityTests(unittest.TestCase):
    def test_key_order_does_not_matter(self):
        self.assertEqual(fingerprint({"a": 1, "b": 2}), fingerprint({"b": 2, "a": 1}))

    def test_types_stay_distinct(self):
        self.assertEqual(len({fingerprint({"v": v}) for v in (1, 1.0, "1", True)}), 4)

    def test_composite_key_has_no_join_collision(self):
        self.assertNotEqual(composite_key("ab", "c"), composite_key("a", "bc"))

    def test_unicode_forms_match(self):
        self.assertEqual(fingerprint({"n": "\u00e9"}), fingerprint({"n": "e\u0301"}))

    def test_rejects_nan_and_non_string_keys(self):
        with self.assertRaises(ValueError):
            canonical_json({"x": float("nan")})
        with self.assertRaises(TypeError):
            canonical_json({1: "x"})

    def test_content_key_field_selection(self):
        a = content_key({"id": 1, "seen": "x"}, ["id"])
        self.assertEqual(a, content_key({"id": 1, "seen": "y"}, ["id"]))
        with self.assertRaises(KeyError):
            content_key({}, ["id"])

    def test_empty_parts_rejected(self):
        for parts in ((), ("", 1), (None,)):
            with self.assertRaises(ValueError):
                composite_key(*parts)

    def test_metadata_not_in_fingerprint(self):
        a = EventEnvelope("s", "k", {"x": 1}, metadata={"received": 1})
        b = EventEnvelope("s", "k", {"x": 1}, metadata={"received": 2})
        self.assertEqual(a.fingerprint, b.fingerprint)
        self.assertEqual(EventEnvelope.from_json(a.to_json()), a)
