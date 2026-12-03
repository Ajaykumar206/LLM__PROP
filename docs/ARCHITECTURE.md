# CrystalGPT System Architecture

## Overview
CrystalGPT is a multimodal AI materials science assistant combining Google Gemini (2.5 Flash / 2.5 Pro), multi-database crystallographic retrieval, leakage-resistant machine learning ensembles, computer vision, X-ray diffraction (XRD) analysis, and interactive 3D WebGL crystal visualization.

## Core Services (`backend/services/`)
1. **Conversational & Multimodal Orchestration (`chat_orchestrator.py`, `gemini_service.py`)**:
   - Multi-turn conversation persistence in SQLAlchemy (`conversations`, `messages`, `uploaded_assets`).
   - SSE token streaming (`POST /api/chat/stream`) with real-time structured payload delivery (`material`, `structure_3d`, `comparison`, `xrd`, `vision`, `ml_prediction`, `follow_ups`).
   - Strict scientific grounding: Gemini interprets tool outputs and explicitly separates `[DFT]`, `[ML-Predicted]`, `[Derived]`, and `[Unavailable]` properties.
2. **Material Identification & Formula Parsing (`formula_parser_service.py`)**:
   - Pymatgen `Composition` parsing, stoichiometric ratios, weight/atomic %, oxidation-state guesses, and common mineral/material name resolution (with PubChem API fallback).
3. **Scientific Database Connectors (`backend/services/databases/`)**:
   - **Local 10,000-Material DFT Dataset** + **10,081 CIF files**
   - **Materials Project API v2** (`materials_project_connector.py`)
   - **AFLOW AFLUX API** (`aflow_connector.py`)
   - **OQMD REST API** (`oqmd_connector.py`)
   - **NOMAD Repository API v1** (`nomad_connector.py`)
   - **PubChem PUG REST API** (`pubchem_connector.py`)
   - Every property records `source`, `method`, `material_id`, `conditions`, `uncertainty`, and `retrieved_at`.
4. **Leakage-Resistant ML Engine (`ml/`, `ml_prediction_service.py`)**:
   - **Composition-Disjoint Splitting**: `GroupShuffleSplit` on `reduced_formula` (0% formula overlap across Train/Val/Test).
   - **Two Feature Tiers**: Composition-Only (91 elemental/stoichiometric descriptors) and Structure-Aware (+13 lattice/symmetry/packing descriptors).
   - **Regularized Ensembles**: XGBoost + HistGradientBoosting + RandomForest (with Ridge/MLP baselines compared on validation).
   - **Uncertainty & OOD**: Split-conformal 90% prediction intervals calibrated on validation residuals + PCA standardized distance Out-of-Distribution detector.
5. **Crystallography & 3D Visualization (`crystal_structure_service.py`, `CrystalViewer3D.tsx`)**:
   - Pymatgen `SpacegroupAnalyzer` + ASE structure validation + coordination geometry + bond lengths/angles + supercell expansion (`1x1x1` to `3x3x3`).
6. **Multimodal Vision & XRD (`image_analysis_service.py`, `xrd_analysis_service.py`)**:
   - OpenCV preprocessing (CLAHE, Laplacian sharpness, Canny contours, Hough circles, 2D FFT periodicity) + Gemini Vision JSON extraction + database cross-checking.
   - Numerical XRD (`scipy.signal.find_peaks`, Bragg d-spacing, Pymatgen `XRDCalculator` reference CIF phase matching) and XRD plot image digitization.
7. **Comparison & Scientific Reports (`comparison_service.py`, `report_service.py`)**:
   - Multi-material property tables & charts + Markdown, JSON, and ReportLab PDF dossier export.
