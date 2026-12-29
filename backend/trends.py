from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

UTC = timezone.utc

def parse_time(value):
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.tzinfo is None:
        raise ValueError("Time must include a timezone")
    return date.astimezone(UTC)

def bucket_start(date, interval):
    date = date.astimezone(UTC)
    if interval == "hour":
        return date.replace(minute=0, second=0, microsecond=0)
    day = date.replace(hour=0, minute=0, second=0, microsecond=0)
    if interval == "day":
        return day
    if interval == "week":
        return day - timedelta(days=day.weekday())
    if interval == "month":
        return day.replace(day=1)
    raise ValueError("Interval must be auto, hour, day, week or month")

def choose_interval(start, end):
    hours = (end - start).total_seconds() / 3600
    if hours <= 48:
        return "hour"
    if hours <= 60 * 24:
        return "day"
    if hours <= 365 * 24:
        return "week"
    return "month"

def build_trend(points, uploaded_at, analyzed_at, start=None, end=None, interval="auto"):
    earliest, latest = parse_time(uploaded_at), parse_time(analyzed_at)
    first = max(earliest, parse_time(start)) if start else earliest
    last = min(latest, parse_time(end)) if end else latest
    if first > last:
        raise ValueError("The selected range does not overlap the video timeline")
    if interval == "auto":
        interval = choose_interval(first, last)
    if interval not in ("hour", "day", "week", "month"):
        raise ValueError("Interval must be auto, hour, day, week or month")
    grouped = defaultdict(Counter)
    for point in points:
        published = parse_time(point["published_at"])
        if first <= published <= last:
            grouped[bucket_start(published, interval)][point["sentiment"]] += 1
    buckets = []
    for date, counts in sorted(grouped.items()):
        total = sum(counts.values())
        buckets.append({"time": date.isoformat(), "count": total,
                        "positive": round(counts["positive"] * 100 / total, 1),
                        "neutral": round(counts["neutral"] * 100 / total, 1),
                        "negative": round(counts["negative"] * 100 / total, 1)})
    return {"uploaded_at": earliest.isoformat(), "start": first.isoformat(),
            "end": last.isoformat(), "available_until": latest.isoformat(),
            "interval": interval, "buckets": buckets}
