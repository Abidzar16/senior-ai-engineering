#!/usr/bin/env bash
# Disalin dan dijalankan sekali di pod baru (template RunPod PyTorch 2.x, CUDA 12.x).
set -euo pipefail

cd /workspace
if [ ! -d senior-ai-engineering ]; then
  git clone "${REPO_URL:-https://github.com/Abidzar16/senior-ai-engineering.git}" senior-ai-engineering
fi
cd senior-ai-engineering
pip install -U pip
pip install vllm
pip install -r requirements.txt
cp -n .env.example .env || true
python -m scripts.make_dummy_data
echo "Selesai. Isi .env, lalu jalankan: bash serving/start_vllm.sh"
