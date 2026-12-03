# Deploying CrystalGPT to Render

This repository is pre-configured for **1-click Render deployment** via [`render.yaml`](render.yaml), [`build.sh`](build.sh), and [`Dockerfile`](Dockerfile).

## 1. Push to GitHub
Make sure `models/crystalgpt/crystalgpt_bundle.joblib` (39.4 MB) and `outputs/ml_evaluation/generalization_report.json` are committed so Render starts immediately without re-training at build time:

```bash
cd LLM__PROP
git add .
git commit -m "Prepare CrystalGPT for Render deployment"
git push origin main
```

## 2. Deploy on Render (Blueprint or Web Service)

### Option A: Blueprint (`render.yaml`)
1. Go to [Render Dashboard](https://dashboard.render.com/) -> **New +** -> **Blueprint**.
2. Connect your GitHub repository (if `LLM__PROP` is a subfolder inside a parent repo, set **Root Directory** to `LLM__PROP`).
3. Render reads [`render.yaml`](render.yaml):
   - **Runtime**: `Python` (`3.11.9`) + Node (`20.18.0`)
   - **Build Command**: `chmod +x build.sh && ./build.sh`
   - **Start Command**: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT --workers 1`
   - **Health Check Path**: `/api/health`
4. Add your **Environment Variables**:
   - `GEMINI_API_KEY`: Your Google Gemini API key (required for AI chat & vision)
   - `MP_API_KEY`: Your Materials Project API key (required for live MP lookups & CIFs)
   - `DATABASE_URL`: *(Recommended for persistence)* Render PostgreSQL **Internal/External Database URL** (`postgres://...` is automatically converted to `postgresql+psycopg2://...`). If omitted, falls back to ephemeral local SQLite.
   - `CORS_ORIGINS`: `*` (or your Vercel/custom frontend domain)

### Option B: Docker Web Service
1. In Render -> **New +** -> **Web Service** -> select **Docker**.
2. Add the same environment variables (`GEMINI_API_KEY`, `MP_API_KEY`, `DATABASE_URL`, `CORS_ORIGINS`).

## 3. Verify Deployment
Once live at `https://<your-service>.onrender.com`:
- **Web App**: `https://<your-service>.onrender.com/`
- **Health**: `https://<your-service>.onrender.com/api/health`
- **API Docs**: `https://<your-service>.onrender.com/docs`
