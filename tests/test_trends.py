import unittest
from backend.trends import build_trend

class TrendTests(unittest.TestCase):
    def test_buckets_and_boundaries(self):
        points = [
            {"published_at": "2024-01-01T23:00:00Z", "sentiment": "positive"},
            {"published_at": "2024-01-02T01:00:00+02:00", "sentiment": "negative"},
            {"published_at": "2024-01-03T00:00:00Z", "sentiment": "neutral"}
        ]
        trend = build_trend(points, "2024-01-01T00:00:00Z", "2024-01-04T00:00:00Z",
                            end="2024-01-02T00:00:00Z", interval="day")
        self.assertEqual(len(trend["buckets"]), 1)
        self.assertEqual(trend["buckets"][0]["positive"], 50.0)
        self.assertEqual(trend["buckets"][0]["count"], 2)

    def test_auto_and_invalid_ranges(self):
        trend = build_trend([], "2020-01-01T00:00:00Z", "2024-01-01T00:00:00Z")
        self.assertEqual(trend["interval"], "month")
        with self.assertRaises(ValueError):
            build_trend([], "2020-01-01T00:00:00Z", "2024-01-01T00:00:00Z",
                        start="2025-01-01T00:00:00Z")
        with self.assertRaises(ValueError):
            build_trend([], "2020-01-01T00:00:00Z", "2024-01-01T00:00:00Z", interval="bad")

if __name__ == "__main__":
    unittest.main()
