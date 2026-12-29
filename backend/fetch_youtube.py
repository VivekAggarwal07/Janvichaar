from urllib.parse import parse_qs, urlparse
import os
import random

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
    # Reservoir sampling gives comments throughout the available timeline a chance
    # of being analyzed without running the models on every comment.
    comments = []
    seen = 0
    token = None
    while True:
        response = youtube.commentThreads().list(
            part="snippet", videoId=video_id, maxResults=100,
            textFormat="plainText", order="time", pageToken=token
        ).execute()
        for item in response.get("items", []):
            snippet = item["snippet"]["topLevelComment"]["snippet"]
            text = snippet.get("textDisplay", "").strip()
            if not text or not snippet.get("publishedAt"):
                continue
            record = {"text": text, "published_at": snippet["publishedAt"]}
            seen += 1
            if max_comments is None or len(comments) < max_comments:
                comments.append(record)
            elif max_comments > 0:
                index = random.randrange(seen)
                if index < max_comments:
                    comments[index] = record
        token = response.get("nextPageToken")
        if not token:
            break
    random.shuffle(comments)
    return {"uploaded_at": uploaded_at, "comments": comments, "comments_seen": seen}

def get_youtube_comments(video_url, max_comments=200):
    return [item["text"] for item in get_youtube_video_data(video_url, max_comments)["comments"]]
