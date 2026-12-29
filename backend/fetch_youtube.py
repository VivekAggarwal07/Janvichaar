from urllib.parse import parse_qs, urlparse
import os

from dotenv import load_dotenv
from googleapiclient.discovery import build

load_dotenv()

def extract_video_id(url):
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    parts = parsed.path.strip("/").split("/")
    if host == "youtu.be":
        video_id = parts[0]
    elif host in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        elif len(parts) >= 2 and parts[0] in ("shorts", "live", "embed"):
            video_id = parts[1]
        else:
            video_id = ""
    else:
        video_id = ""
    if not video_id:
        raise ValueError("Enter a valid YouTube video URL")
    return video_id

def get_youtube_video_data(video_url, max_comments=200):
    video_id = extract_video_id(video_url)
    key = os.getenv("YOUTUBE_API_KEY")
    if not key:
        raise RuntimeError("YOUTUBE_API_KEY is not configured")
    youtube = build("youtube", "v3", developerKey=key, cache_discovery=False)
    videos = youtube.videos().list(part="snippet", id=video_id).execute().get("items", [])
    if not videos:
        raise ValueError("Video not found or unavailable")
    uploaded_at = videos[0]["snippet"]["publishedAt"]
    # Fetch only the requested top-ranked comments and stop at the cap.
    limit = max(0, min(max_comments if max_comments is not None else 200, 200))
    comments = []
    token = None
    while len(comments) < limit:
        response = youtube.commentThreads().list(
            part="snippet", videoId=video_id, maxResults=min(100, limit - len(comments)),
            textFormat="plainText", order="relevance", pageToken=token
        ).execute()
        for item in response.get("items", []):
            snippet = item["snippet"]["topLevelComment"]["snippet"]
            text = snippet.get("textDisplay", "").strip()
            if text and snippet.get("publishedAt"):
                comments.append({"text": text, "published_at": snippet["publishedAt"]})
        token = response.get("nextPageToken")
        if not token:
            break
    return {"uploaded_at": uploaded_at, "comments": comments[:limit], "comments_seen": len(comments)}

def get_youtube_comments(video_url, max_comments=200):
    return [item["text"] for item in get_youtube_video_data(video_url, max_comments)["comments"]]
