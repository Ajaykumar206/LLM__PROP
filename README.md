# CrystalGPT — AI-Powered Multimodal Crystalline Material Intelligence Platform

**CrystalGPT** is a production-quality ChatGPT-style scientific AI assistant specialized in crystalline materials, combining **Google Gemini**, **Materials Project / AFLOW / OQMD / NOMAD / PubChem**, **leakage-resistant ML ensembles**, **Pymatgen & ASE crystallography**, **OpenCV + Gemini Vision**, **XRD phase analysis**, and **interactive 3D Three.js visualization**.

## Quick Start

### 1. Environment Configuration
Copy `.env.example` to `.env` inside `LLM__PROP/` and set your backend-only keys:
```env
GEMINI_API_KEY=your_gemini_api_key
MP_API_KEY=your_materials_project_api_key
DATABASE_URL=   # Optional PostgreSQL URL; defaults to local SQLite data/crystalgpt.db
```

### 2. Backend Setup & ML Training
```bash
pip install -r requirements.txt
python ml/train_pipeline.py
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run build   # Or `npm run dev` for hot reload at http://localhost:5173
```

### 4. Run Tests
```bash
pytest -v
```
