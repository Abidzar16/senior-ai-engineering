#!/usr/bin/env bash
# Menjalankan vLLM di pod RunPod. Uji coba: 1x RTX A5000 24 GB atau 1x L4 24 GB cukup untuk model 7B (bf16).
# --enable-auto-tool-choice dan --tool-call-parser hermes wajib supaya Qwen2.5 bisa memanggil tool.
set -euo pipefail

MODEL="${MODEL_NAME:-Qwen/Qwen2.5-7B-Instruct}"
PORT="${PORT:-8000}"

python -m vllm.entrypoints.openai.api_server \
  --model "$MODEL" \
  --served-model-name "$MODEL" \
  --host 0.0.0.0 --port "$PORT" \
  --max-model-len 16384 \
  --gpu-memory-utilization 0.85 \
  --enable-auto-tool-choice \
  --tool-call-parser hermes \
  --api-key "${VLLM_API_KEY:-EMPTY}"
