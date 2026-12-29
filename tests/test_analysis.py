import unittest
from types import ModuleType
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend import app as api
from backend import sentiment_model
from backend.auth import current_user

class AnalysisTests(unittest.TestCase):
    def setUp(self):
        api.analysis_history.clear()
        api.analysis_results.clear()
        api.analysis_owners.clear()
        api.app.dependency_overrides[current_user] = lambda: {"id": 1}
        fetch = ModuleType("backend.fetch_youtube")
        fetch.get_youtube_video_data = lambda url, max_comments=200: {
            "uploaded_at": "2020-01-01T00:00:00Z", "comments_seen": 50,
            "comments": [
                {"text": "I love this", "published_at": "2021-01-01T12:00:00Z"},
                {"text": "This sucks", "published_at": "2021-01-02T12:00:00Z"},
                {"text": "Maybe later", "published_at": "2021-01-02T15:00:00Z"}
            ]}
        self.fetch_patch = patch.dict("sys.modules", {"backend.fetch_youtube": fetch})
        self.fetch_patch.start()
        def sentiment(texts, **kwargs):
            return [{"label": "3 stars", "score": 0.9} for text in texts]
        def emotion(texts, **kwargs):
            return [{"label": "joy" if "love" in text else "anger" if "sucks" in text else "neutral",
                     "score": 0.9} for text in texts]
        self.model_patch = patch.object(sentiment_model, "get_pipelines", return_value=(sentiment, emotion))
        self.model_patch.start()
        self.client = TestClient(api.app)

    def tearDown(self):
        self.client.close()
        api.app.dependency_overrides.clear()
        self.model_patch.stop()
        self.fetch_patch.stop()

    def test_analysis_visualization_and_filter(self):
        response = self.client.post("/analyze", json={"platform": "youtube", "input": "https://youtube.com/watch?v=test"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["comments_analyzed"], 3)
        self.assertEqual(data["sentiment_stats"], {"positive": 33.3, "negative": 33.3, "neutral": 33.3})
        self.assertEqual(data["emotion_stats"], {"joy": 33.3, "anger": 33.3, "neutral": 33.3})
        filtered = self.client.post("/filter-comments", json={
            "keyword": "anger", "filter_type": "emotion", "analysis_id": data["analysis_id"]})
        self.assertEqual(filtered.json()["comments"][0]["text"], "This sucks")
        trends = self.client.get("/sentiment-trends", params={
            "analysis_id": data["analysis_id"], "interval": "day"}).json()
        self.assertEqual(trends["uploaded_at"], "2020-01-01T00:00:00+00:00")
        self.assertEqual([b["positive"] for b in trends["buckets"]], [100.0, 0.0])
        self.assertEqual([b["count"] for b in trends["buckets"]], [1, 2])
        self.assertEqual(trends["comments_seen"], 50)
        filtered_trend = self.client.get("/sentiment-trends", params={
            "analysis_id": data["analysis_id"], "interval": "hour",
            "start": "2021-01-02T00:00:00Z", "end": "2021-01-02T13:00:00Z"}).json()
        self.assertEqual(len(filtered_trend["buckets"]), 1)
        self.assertEqual(filtered_trend["buckets"][0]["negative"], 100.0)
        self.assertEqual(self.client.get("/sentiment-trends", params={
            "analysis_id": data["analysis_id"], "interval": "invalid"}).status_code, 400)
        self.assertEqual(self.client.get("/latest-analysis?platform=youtube").json()["analysis"], data)
        self.assertEqual(self.client.get("/platform-stats").json()["youtube"]["total_comments"], 3)
        api.app.dependency_overrides[current_user] = lambda: {"id": 2}
        self.assertEqual(self.client.get("/analysis-history").json()["history"], [])
        self.assertEqual(self.client.get("/sentiment-trends", params={"analysis_id": data["analysis_id"]}).status_code, 404)
        self.assertEqual(self.client.post("/filter-comments", json={
            "keyword": "anger", "filter_type": "emotion", "analysis_id": data["analysis_id"]}).status_code, 404)

    def test_all_mode_requests_unlimited_comments(self):
        import sys
        from unittest.mock import Mock
        fetch = sys.modules["backend.fetch_youtube"]
        fetch.get_youtube_video_data = Mock(wraps=fetch.get_youtube_video_data)
        response = self.client.post("/analyze", json={
            "platform": "youtube", "input": "https://youtube.com/watch?v=test", "mode": "all"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["mode"], "all")
        fetch.get_youtube_video_data.assert_called_once_with("https://youtube.com/watch?v=test", max_comments=None)
        self.assertEqual(self.client.post("/analyze", json={
            "platform": "youtube", "input": "x", "mode": "invalid"}).status_code, 422)

    def test_routes_and_errors(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/analysis-history").json()["history"], [])
        self.assertEqual(self.client.post("/analyze", json={"platform": "other", "input": "x"}).status_code, 400)
        self.assertEqual(self.client.post("/filter-comments", json={"keyword": "joy", "filter_type": "emotion"}).status_code, 404)
        self.assertEqual(self.client.post("/filter-comments", json={"keyword": "x", "filter_type": "other"}).status_code, 400)

if __name__ == "__main__":
    unittest.main()
