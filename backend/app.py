from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import logging
from threading import Lock
from typing import Optional, Literal

from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from .trends import build_trend
from .auth import router as auth_router, current_user, check_origin, COOKIE, DEMO_EMAIL, token_hash
from .seed_demo import ensure_demo

app = FastAPI()
logger = logging.getLogger(__name__)
app.include_router(auth_router)

@app.on_event("startup")
def initialize_demo():
    ensure_demo()

def analysis_user(request: Request, user=Depends(current_user)):
    if user.get("email") == DEMO_EMAIL:
        # Public demo visitors must not see each other's analyses.
        return {**user, "id": "demo:" + token_hash(request.cookies[COOKIE])}
    return user

def authenticated_write(request: Request, user=Depends(analysis_user)):
    check_origin(request)
    return user

class AnalyzeRequest(BaseModel):
    platform: str
    input: str
    mode: Literal["top"] = "top"

class FilterRequest(BaseModel):
    keyword: str
    filter_type: str
    limit: Optional[int] = 20
    analysis_id: Optional[int] = None

# In-memory history is scoped to this server process.
analysis_history = []
analysis_results = []
analysis_owners = []
analysis_lock = Lock()

def normalize_stats(counts, total):
    return {key: round(value * 100 / total, 1) if total else 0.0
            for key, value in counts.items()}

def classify_confidence(score):
    if score >= 0.8:
        return "high"
    if score >= 0.6:
        return "medium"
    if score >= 0.4:
        return "low"
    return "very_low"

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/analyze")
def analyze(request: AnalyzeRequest, user=Depends(authenticated_write)):
    platform = request.platform.strip().lower()
    url = request.input.strip()
    if platform not in ("youtube", "reddit") or not url:
        raise HTTPException(400, "Choose YouTube or Reddit and enter a URL")
    try:
        if platform == "youtube":
            from .fetch_youtube import get_youtube_video_data
            source = get_youtube_video_data(url, max_comments=200)
        else:
            from .fetch_reddit import get_reddit_post_data
            source = get_reddit_post_data(url, max_comments=200)
        records = source["comments"]
        comments = [record["text"] for record in records]
        if not comments:
            raise HTTPException(404, "No comments found")
        from .sentiment_model import analyze_comments
        results, categorized = analyze_comments(comments)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception:
        logger.exception("Analysis failed")
        raise HTTPException(502, "Unable to fetch or analyze comments. Check API credentials and server logs.")

    sentiment = Counter(item["sentiment"]["label"].lower() for item in results)
    emotion = Counter(item["emotion"]["label"].lower() for item in results)
    timestamp = datetime.now(timezone.utc).isoformat()
    entry = {"platform": platform, "url": url, "timestamp": timestamp,
             "stats": {"total_comments": len(results), "sentiment": dict(sentiment), "emotion": dict(emotion)}}
    samples = []
    for item in results[:10]:
        sample = {"text": item["text"]}
        for kind in ("sentiment", "emotion"):
            prediction = item[kind]
            sample[kind] = {"label": prediction["label"].lower(), "score": prediction["score"],
                            "confidence": classify_confidence(prediction["score"])}
        samples.append(sample)
    response = {"platform": platform.capitalize(), "url": url, "comments_analyzed": len(results),
                "sentiment_stats": normalize_stats(sentiment, len(results)),
                "emotion_stats": normalize_stats(emotion, len(results)), "sample_comments": samples,
                "timestamp": timestamp, "uploaded_at": source["uploaded_at"],
                "comments_seen": source.get("comments_seen", len(records)), "mode": request.mode}
    categorized["_trend"] = [
        {"published_at": record["published_at"], "sentiment": result["sentiment"]["label"].lower()}
        for record, result in zip(records, results)
    ]
    with analysis_lock:
        response["analysis_id"] = len(analysis_history)
        analysis_history.append(entry)
        analysis_results.append((categorized, response))
        analysis_owners.append(user["id"])
    return response

@app.post("/filter-comments")
def filter_comments(request: FilterRequest, user=Depends(authenticated_write)):
    kind = request.filter_type.lower()
    if kind not in ("sentiment", "emotion"):
        raise HTTPException(400, "Invalid filter type")
    index = request.analysis_id if request.analysis_id is not None else next(
        (i for i in range(len(analysis_results) - 1, -1, -1) if analysis_owners[i] == user["id"]), -1)
    if index < 0 or index >= len(analysis_results) or analysis_owners[index] != user["id"]:
        raise HTTPException(404, "Analysis not found")
    matches = analysis_results[index][0][kind].get(request.keyword.lower(), [])
    return {"keyword": request.keyword.lower(), "type": kind, "count": len(matches),
            "comments": matches[:max(0, request.limit if request.limit is not None else 20)]}

@app.get("/analysis-history")
def get_analysis_history(limit: int = 5, user=Depends(analysis_user)):
    entries = [entry for entry, owner in zip(analysis_history, analysis_owners) if owner == user["id"]]
    return {"history": entries[-min(limit, 100):][::-1] if limit > 0 else []}

@app.get("/platform-stats")
def get_platform_stats(user=Depends(analysis_user)):
    stats = {platform: Counter() for platform in ("reddit", "youtube")}
    for entry, owner in zip(analysis_history, analysis_owners):
        if owner != user["id"]:
            continue
        target = stats[entry["platform"]]
        target["total_analyses"] += 1
        target["total_comments"] += entry["stats"]["total_comments"]
        for kind in ("sentiment", "emotion"):
            for label, count in entry["stats"][kind].items():
                target[f"{kind}_{label}"] += count
    for target in stats.values():
        total = target["total_comments"]
        for key in list(target):
            if key.startswith(("sentiment_", "emotion_")) and total:
                target[key] = round(target[key] * 100 / total, 1)
    return stats

@app.get("/sentiment-trends")
def get_sentiment_trends(platform: str = "youtube", analysis_id: Optional[int] = None,
                         start: Optional[str] = None, end: Optional[str] = None,
                         interval: str = "auto", user=Depends(analysis_user)):
    if platform.lower() not in ("youtube", "reddit"):
        raise HTTPException(400, "Unsupported platform")
    if analysis_id is None:
        analysis_id = next((i for i in range(len(analysis_results) - 1, -1, -1)
                            if analysis_owners[i] == user["id"] and analysis_results[i][1]["platform"].lower() == platform.lower()), None)
    if analysis_id is None:
        return {"buckets": [], "uploaded_at": None, "start": None, "end": None, "interval": interval}
    if analysis_id < 0 or analysis_id >= len(analysis_results) or analysis_owners[analysis_id] != user["id"]:
        raise HTTPException(404, "Analysis not found")
    categorized, response = analysis_results[analysis_id]
    try:
        trend = build_trend(categorized["_trend"], response["uploaded_at"], response["timestamp"],
                            start, end, interval)
        return {**trend, "analysis_id": analysis_id, "comments_analyzed": response["comments_analyzed"],
                "comments_seen": response["comments_seen"]}
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@app.get("/latest-analysis")
def get_latest_analysis(platform: str, user=Depends(analysis_user)):
    for (_, response), owner in reversed(list(zip(analysis_results, analysis_owners))):
        if owner == user["id"] and response["platform"].lower() == platform.lower():
            return {"analysis": response}
    return {"analysis": None}


@app.get("/top-comments")
@app.get("/latest-comments")
def get_comments(platform: Optional[str] = None, user=Depends(analysis_user)):
    comments = []
    for (_, response), owner in reversed(list(zip(analysis_results, analysis_owners))):
        if owner != user["id"]:
            continue
        if platform and response["platform"].lower() != platform.lower():
            continue
        for sample in response["sample_comments"]:
            comments.append({"user": "Anonymous", "content": sample["text"],
                             "sentiment": sample["sentiment"]["label"],
                             "time": response["timestamp"], "platform": response["platform"]})
    return {"comments": comments[:10]}

# Register the catch-all static mount after all API routes.
app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="static")
