import os
from datetime import datetime, timezone
from urllib.parse import urlparse

import praw
from dotenv import load_dotenv

load_dotenv()

def get_reddit_post_data(post_url, max_comments=200):
    host = (urlparse(post_url).hostname or "").lower()
    if host not in ("reddit.com", "www.reddit.com", "old.reddit.com", "m.reddit.com", "redd.it"):
        raise ValueError("Enter a valid Reddit post URL")
    reddit = praw.Reddit(
        client_id=os.getenv("REDDIT_CLIENT_ID"),
        client_secret=os.getenv("REDDIT_SECRET") or os.getenv("REDDIT_CLIENT_SECRET"),
        user_agent=os.getenv("REDDIT_USER_AGENT")
    )
    submission = reddit.submission(url=post_url)
    submission.comment_sort = "top"
    submission.comments.replace_more(limit=0)
    comments = []
    for comment in submission.comments.list():
        if getattr(comment, "body", "").strip() and comment.body not in ("[deleted]", "[removed]"):
            comments.append({"text": comment.body, "score": getattr(comment, "score", 0), "published_at": datetime.fromtimestamp(
                comment.created_utc, timezone.utc).isoformat()})
    comments.sort(key=lambda item: item["score"], reverse=True)
    limit = max(0, min(max_comments if max_comments is not None else 200, 200))
    return {"uploaded_at": datetime.fromtimestamp(submission.created_utc, timezone.utc).isoformat(),
            "comments": comments[:limit], "comments_seen": min(len(comments), limit)}

def get_reddit_comments(post_url, max_comments=200):
    return [item["text"] for item in get_reddit_post_data(post_url, max_comments)["comments"]]
