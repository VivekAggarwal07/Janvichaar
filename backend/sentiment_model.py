from functools import lru_cache

@lru_cache(maxsize=1)
def get_pipelines():
    from transformers import pipeline
    sentiment = pipeline("text-classification",
                         model="nlptown/bert-base-multilingual-uncased-sentiment")
    emotion = pipeline("text-classification",
                       model="j-hartmann/emotion-english-distilroberta-base")
    return sentiment, emotion

# Label mappings
sentiment_map = {
    "1 star": "Negative",
    "2 stars": "Negative",
    "3 stars": "Neutral",
    "4 stars": "Positive",
    "5 stars": "Positive"
}

emotion_map = {
    "anger": "Anger",
    "disgust": "Disgust",
    "fear": "Fear",
    "joy": "Joy",
    "neutral": "Neutral",
    "sadness": "Sadness",
    "surprise": "Surprise"
}

# Custom override rules
EMOTION_OVERRIDES = {
    ":(": "sadness",
    "💢": "anger",
    "😡": "anger",
    "😍": "joy",
    "💔": "sadness",
    "crao": "anger",  # Common typo handling
    "crap": "anger",
    "blikn": "anger"  # Typo for "blink"
}

SENTIMENT_KEYWORDS = {
    "positive": ["recommend", "love", "best", "helping", "awesome", "great"],
    "negative": ["crao", "blikn", "fearmongering", "hot garbage", "sucks", "worst"],
    "neutral": ["maybe", "perhaps", "consider", "possibly"]
}

def analyze_comments(comments: list):
    sentiment_pipeline, emotion_pipeline = get_pipelines()
    results = []
    categorized = {
        'sentiment': {'positive': [], 'negative': [], 'neutral': []},
        'emotion': {e.lower(): [] for e in emotion_map.values()}
    }
    
    # Run inference in batches to make large analyses more practical.
    for offset in range(0, len(comments), 16):
        batch = [text.strip() for text in comments[offset:offset + 16]]
        sentiments = sentiment_pipeline(batch, truncation=True, batch_size=16)
        emotions = emotion_pipeline(batch, truncation=True, batch_size=16)
        for text, sentiment, emotion in zip(batch, sentiments, emotions):
            text_lower = text.lower()
            sentiment_score = sentiment["score"]
            base_sentiment = sentiment_map.get(sentiment["label"], "Neutral")
            final_sentiment = base_sentiment if sentiment_score >= 0.4 else "Neutral"
            for sentiment_type, keywords in SENTIMENT_KEYWORDS.items():
                if any(kw in text_lower for kw in keywords):
                    final_sentiment = sentiment_type.capitalize()
                    break

            base_emotion = emotion_map.get(emotion["label"], "Neutral")
            emotion_score = emotion["score"]
            final_emotion = base_emotion
            for key, label in EMOTION_OVERRIDES.items():
                if key in text_lower or key in text:
                    final_emotion = label.capitalize()
                    break
            if emotion_score < 0.5:
                final_emotion = "Neutral"

            result = {
                "text": text,
                "sentiment": {"label": final_sentiment, "score": round(sentiment_score, 4),
                              "original_label": base_sentiment},
                "emotion": {"label": final_emotion, "score": round(emotion_score, 4),
                            "original_label": base_emotion}
            }
            results.append(result)
            categorized["sentiment"][final_sentiment.lower()].append(result)
            categorized["emotion"][final_emotion.lower()].append(result)
    return results, categorized