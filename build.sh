#!/usr/bin/env bash
set -o errexit

echo "=========================================================="
echo " Starting CrystalGPT Production Build on Render"
echo "=========================================================="

echo "--> [1/3] Building React Frontend SPA..."
cd frontend
export NODE_OPTIONS="${NODE_OPTIONS:-} --max-old-space-size=1536"
npm install --no-audit --no-fund
npm run build
cd ..

echo "--> [2/3] Installing Python Dependencies..."
python -m pip install --upgrade pip
python -m pip install --no-cache-dir -r requirements.txt
python -c "from rapidocr import RapidOCR; RapidOCR()" || true

echo "--> [3/3] Verifying CrystalGPT ML Bundle..."
if [ ! -f "models/crystalgpt/crystalgpt_bundle.joblib" ]; then
    echo "ML bundle missing; training CrystalGPT ML ensemble..."
    python -u ml/train_pipeline.py
else
    echo "Found pre-trained ML bundle at models/crystalgpt/crystalgpt_bundle.joblib"
fi

echo "=========================================================="
echo " CrystalGPT Build Completed Successfully!"
echo "=========================================================="
