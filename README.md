# JanVichaar 🎯
A real-time sentiment analysis and emotion detection platform analyzing public opinions from YouTube and Reddit using Transformer-based models.

## 🚀 Introduction

**JanVichaar** is a powerful sentiment analysis system that scrapes comments from popular social media platforms (YouTube and Reddit) and evaluates the emotional tone of the discussions. It leverages state-of-the-art Natural Language Processing models to classify comments as **positive**, **neutral**, or **negative**. The application is built with a clean frontend, robust backend, and a high-performing transformer model.

---

## 🧠 Features

- 🔍 Real-time sentiment detection from YouTube and Reddit comments
- 🤖 Transformer-based sentiment model 
- 📊 Dashboard with visual analytics and flowcharts
- 🌐 Fast and interactive UI built with modern web technologies
- 📦 Packaged for deployment and scalability

---

## 🛠️ Tech Stack

| Layer       | Technologies Used                                |
|------------|--------------------------------------------------|
| Frontend   | HTML, CSS, JavaScript                            |
| Backend    | Python, FastAPI                                  |
| Machine Learning | Transformers, PRAW (Reddit API), YouTube API |
| Visualization | Matplotlib, Seaborn, WordCloud                |
| Hosting    | GitHub Pages / Render     |

---

For emotion classification:

```python
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from scipy.special import softmax
import torch

tokenizer = AutoTokenizer.from_pretrained("cardiffnlp/twitter-roberta-base-sentiment")
model = AutoModelForSequenceClassification.from_pretrained("cardiffnlp/twitter-roberta-base-sentiment")

def analyze_sentiment(text):
    encoded_input = tokenizer(text, return_tensors='pt', truncation=True)
    with torch.no_grad():
        output = model(**encoded_input)
    scores = softmax(output.logits.numpy()[0])
    labels = ['negative', 'neutral', 'positive']
    return labels[scores.argmax()], float(scores.max())
```

## Installation and usage

Run these commands from the project directory containing `backend` and `frontend`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.app:app --reload
```

Open http://localhost:8000 in your browser. The API serves the dashboard and its endpoints from the same address.

Configure the following values in a `.env` file in the project directory before analyzing comments.

- `YOUTUBE_API_KEY` for YouTube
- `REDDIT_CLIENT_ID`, `REDDIT_SECRET`, and `REDDIT_USER_AGENT` for Reddit

The first analysis downloads the sentiment and emotion models from Hugging Face and can take some time. An internet connection is needed for the model downloads and social platform APIs. Select a platform and enter a YouTube video URL or Reddit post URL. The dashboard shows analyzed comments, the emotion breakdown, and a sentiment trend from the video's publication time to the analysis time. Choose a time range, grouping interval, and sentiment category in the trend controls. Custom times use your local timezone. Grouping boundaries use UTC.

Choose Random sample to analyze up to 200 comments sampled across the available timeline, or All available comments to analyze every comment returned by the platform. YouTube includes top-level comments only. Reddit includes available replies. Trend points reflect the comments analyzed. Empty periods have no observations. Paging through large videos can take time and consume YouTube API quota. History is stored in memory and resets when the server restarts.

### Accounts and pricing

Create an account at http://localhost:8000/signup.html, then log in to access the dashboard. Passwords require at least 12 characters. Accounts and sessions are stored in `data/accounts.sqlite3`. Set `JANVICHAR_DB` to use a different database path. Analysis results are isolated by account and remain in server memory until restart.

For a local demo account, run `python -m backend.seed_demo` from the project directory. Log in with `demo@example.com` and `JanVicharDemo2026!`. The command leaves an existing account with that email unchanged. Do not seed this public credential on a shared or production deployment.

Pricing selections save a preference only. Billing, payment collection, and planned paid features are not implemented. For HTTPS deployments, set `COOKIE_SECURE=1` and configure a persistent, private database location. Use HTTPS and a production rate limiter before exposing the app publicly.

Run the automated checks with `python -m unittest discover -s tests -v` and `node --check frontend/script.js`. The tests use simulated API responses and model predictions.

### Render deployment

The included `render.yaml` defines a free web service. Connect the repository in Render Blueprints and select the deployment branch. Add `YOUTUBE_API_KEY`, `REDDIT_CLIENT_ID`, `REDDIT_SECRET`, and `REDDIT_USER_AGENT` as secret environment variables in Render to enable platform fetching. Never commit the local `.env` or account database.

The free service uses temporary SQLite storage. Accounts and sessions are lost when the instance restarts, spins down, or redeploys. For persistent accounts, use a paid service with a disk and set `JANVICHAR_DB` to a path on that disk. Transformer inference can exceed free-instance memory. Choose a larger instance if the service runs out of memory. Models download on first analysis.

## Project Structure
```
JanVichaar/
├── frontend/                  # Frontend UI files
│   ├── index.html             # Home page
│   ├── auth.html              # Authentication page
│   ├── login.html             # Login page
│   ├── signup.html            # Signup page
│   ├── pricing.html           # (Optional) Pricing or plans
│   ├── profile.html           # User profile page
│   ├── style.css              # CSS for styling
│   ├── script.js              # Main JS for frontend logic
│   ├── auth.js                # JS for auth logic
│   ├── navigation.js          # JS for navbar and routing
│   └── profile.js             # JS for profile interactivity

├── backend/                   # Backend API & ML logic
│   ├── app.py                 # FastAPI main app
│   ├── fetch_youtube.py       # Fetch comments from YouTube API
│   ├── fetch_reddit.py        # Fetch comments from Reddit API
│   └── sentiment_model.py     # Sentiment analysis using Transformers/VADER

├── .venv/                     # Virtual environment (ignored by Git)
├── .idea/                     # PyCharm IDE config files (can be ignored)
├── .env                       # Environment variables (API keys etc.)
├── check.py                   # Test script for quick checks
├── requirements.txt           # Python dependencies
```

## 📊 Usage Guide

1. Choose a platform: YouTube or Reddit.

2. Enter a topic or keyword.

3. View real-time sentiment results.

4. Analyze emotions with transformer predictions.

5. Explore graphical insights and statistics.

## 📌 Future Plans

1. Add support for Twitter and Instagram

2. Dashboard for historical sentiment tracking

3. User authentication and bookmarking

4. Cloud deployment with Docker + CI/CD pipeline

5. Multilingual sentiment analysis (Hindi, Bengali, etc.)

## 💻 Preview

![WhatsApp Image 2025-04-06 at 23 39 09_56e47c18](https://github.com/user-attachments/assets/2de7561b-2cef-4198-8906-327bd2cfb816)

![WhatsApp Image 2025-04-06 at 23 39 21_18655155](https://github.com/user-attachments/assets/05e59700-2b39-4751-a473-b606ee16924d)

![WhatsApp Image 2025-04-06 at 23 39 45_452090cb](https://github.com/user-attachments/assets/904c6f4d-d08f-4f3e-baed-35c27a909b49)

![WhatsApp Image 2025-04-06 at 23 40 12_40052db0](https://github.com/user-attachments/assets/a0beab1b-9ec5-419b-9ebd-2e2ed85e9c56)

![WhatsApp Image 2025-04-06 at 23 40 23_0b73b794](https://github.com/user-attachments/assets/dfa2c645-ed3e-44ea-a3d0-94bde53729bd)

![WhatsApp Image 2025-04-07 at 01 15 09_c128ee5e](https://github.com/user-attachments/assets/4094f6f2-4e45-4bbd-a16a-c33de775dcf1)

![WhatsApp Image 2025-04-06 at 23 41 52_3a34bc9e](https://github.com/user-attachments/assets/fc571d1b-d4f2-429f-a502-ba57227bb273)

## Contributors

1. Vivek Aggarwal
2. Sankalp Tiwari
3. Ujjwal Chaurasia
4. Himanshu Gupta
5. Gaurav Pawar

made with love <3
