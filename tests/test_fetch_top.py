import os
import unittest
from unittest.mock import MagicMock, patch

from backend.fetch_youtube import get_youtube_video_data

class YouTubeFetchTests(unittest.TestCase):
    def test_stops_at_200_in_relevance_order(self):
        api = MagicMock()
        api.videos.return_value.list.return_value.execute.return_value = {
            "items": [{"snippet": {"publishedAt": "2024-01-01T00:00:00Z"}}]}
        items = [{"snippet": {"topLevelComment": {"snippet": {
            "textDisplay": "Comment " + str(i), "publishedAt": "2024-01-02T00:00:00Z"
        }}}} for i in range(100)]
        api.commentThreads.return_value.list.return_value.execute.side_effect = [
            {"items": items, "nextPageToken": "second"},
            {"items": items, "nextPageToken": "third"}
        ]
        with patch.dict(os.environ, {"YOUTUBE_API_KEY": "test-key"}), patch("backend.fetch_youtube.build", return_value=api):
            result = get_youtube_video_data("https://youtube.com/watch?v=test")
        self.assertEqual(len(result["comments"]), 200)
        calls = api.commentThreads.return_value.list.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(call.kwargs["order"] == "relevance" for call in calls))

if __name__ == "__main__":
    unittest.main()
