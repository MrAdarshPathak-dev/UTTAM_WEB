# UTTAM Web

A lightweight, deployable AI chat web application built with **FastAPI** and a responsive plain **HTML/CSS/JavaScript** frontend. It uses **Groq** as the primary free-tier AI provider with automatic fallback to **Google Gemini**, keeps the backend stateless so every visitor has their own private browser chat history, and runs automated **pytest** checks via **GitHub Actions**.

## Features

- **FastAPI backend** with `/health` liveness check, `GET /` frontend serving, and `POST /chat`.
- **Free-tier AI fallback chain:** Tries Groq first; if Groq fails (e.g. rate limit or timeout), automatically falls back to Gemini.
- **Per-visitor chat history:** Stateless server — each visitor's browser stores its own recent conversation (up to 10 turns / 20 messages) in `localStorage` and sends prior history with each request.
- **Responsive UI (no framework/build step):** Works on desktop and mobile, displays which provider (`groq` or `gemini`) answered each message, includes starter prompts and a **New chat** reset button.
- **Input validation & safe errors:** Server-side Pydantic checks reject blank, oversized (>4,000 chars), or malformed requests (`422`), block client-supplied `"system"` roles, log raw errors server-side, and return safe generic errors to the browser (`503` / `500`).
- **XSS-safe rendering:** All messages render with `textContent`, never `innerHTML`.
- **Automated testing & CI:** 11 mocked `pytest` tests (no API keys required) run automatically on every push and pull request via GitHub Actions.

## Project Structure

```text
UTTAM_WEB/
├── .github/workflows/tests.yml   # GitHub Actions CI (runs pytest on push/PR)
├── ai/provider.py                # Groq (primary) + Gemini (fallback) integration
├── config/settings.py            # Environment loading & model configuration
├── static/                       # Responsive HTML, CSS, and vanilla JS frontend
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── tests/test_api.py             # Mocked pytest suite for API & fallback logic
├── main.py                       # FastAPI app (/ , /health, /chat)
├── pytest.ini                    # Scopes pytest to tests/
├── render.yaml                   # Render deployment blueprint (no secrets)
├── requirements.txt              # Production runtime dependencies
├── requirements-dev.txt          # Development & CI testing dependencies
├── .env.example                  # Safe template for environment variables
└── .gitignore                    # Excludes .env, .venv, caches, later_updates/
```

## Run Locally

```powershell
# 1. Create and activate a virtual environment (first time only)
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install runtime + dev/test dependencies
python -m pip install -r requirements-dev.txt

# 3. Create your local .env from the safe template
Copy-Item .env.example .env
# Then add at least one real key (GROQ_API_KEY and/or GEMINI_API_KEY) to .env

# 4. Run the server
python -m uvicorn main:app --reload
```

Open `http://127.0.0.1:8000` for the chat UI, or `http://127.0.0.1:8000/docs` for FastAPI's interactive API docs.

## Run Tests

```powershell
python -m pytest -v
```

All tests use mocks/fakes and do not require an internet connection or real API keys.

## Environment Variables: Local vs. Render

| Variable | Local (`.env`) | Render Dashboard | Notes |
| --- | --- | --- | --- |
| `GROQ_API_KEY` | Set in `.env` (ignored by Git) | **Set in Render Environment** (`Secret`) | Primary free-tier key from GroqCloud |
| `GROQ_MODEL` | Optional (default `qwen/qwen3.8-27b`) | Optional (or keep default) | Must be available to your Groq account |
| `GEMINI_API_KEY` | Set in `.env` (ignored by Git) | **Set in Render Environment** (`Secret`) | Fallback free-tier key from Google AI Studio |
| `GEMINI_MODEL` | Optional (default `gemini-3.8-flash`) | Optional (or keep default) | Must be available to your Gemini account |

> **What stays local only:** `.env`, `.venv/`, `.pytest_cache/`, `.vscode/`, and `later_updates/`. None of these should ever be pushed to GitHub or uploaded to Render.

## Deploy to Render (Free Tier)

### 1. Push this project to GitHub

```powershell
git init -b main
git status          # Confirm .env, .venv/, and later_updates/ are NOT listed!
git add .
git commit -m "Initial UTTAM Web deployment"
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

After pushing, check the **Actions** tab on GitHub — your `Tests` workflow will run automatically and turn green.

### 2. Create the Web Service on Render

1. Sign in to [Render](https://render.com) with GitHub.
2. Click **New → Web Service** (or **New → Blueprint** to auto-read `render.yaml`).
3. Select your GitHub repository.
4. If configuring manually, use these exact settings:
   - **Runtime:** `Python`
   - **Instance Type:** `Free`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`
5. Under **Environment Variables**, add `GROQ_API_KEY` and `GEMINI_API_KEY` (paste your real keys there — never in GitHub).
6. Click **Create Web Service**. Once deployed, Render gives you a live `https://<service-name>.onrender.com` URL.

*(Using **Railway** instead? Connect the same GitHub repo, use the same start command `uvicorn main:app --host 0.0.0.0 --port $PORT`, and set the exact same environment variables in Railway's **Variables** tab.)*

### Free-tier caveats to know
- Render's free web services **sleep after ~15 minutes of inactivity**, so the first request after a break may take ~30–60 seconds to wake up.
- Never paste secrets or private personal data into a public chat demo — prompts are sent to Groq / Google Gemini APIs, and chat history stays in each visitor's browser `localStorage`.
- Free-tier model availability and rate limits on GroqCloud and Google AI Studio change over time; verify model IDs in each console if requests begin failing with `503`.
