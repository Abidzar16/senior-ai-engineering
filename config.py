"""Konfigurasi bersama. Semua nilai dibaca dari environment atau file .env.

ENV_FILE memilih file lain, misalnya ENV_FILE=.env.local-ollama untuk testing lokal.
Variabel yang sudah ada di environment tidak ditimpa oleh isi file.
"""
import json
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    _env_file = Path(os.getenv("ENV_FILE", ".env"))
    load_dotenv(_env_file if _env_file.is_absolute() else Path(__file__).parent / _env_file)
except ImportError:
    pass

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
SOP_DIR = DATA_DIR / "sop"
INDEX_DIR = DATA_DIR / "index"
TICKETS_DB = Path(os.getenv("TICKETS_DB", DATA_DIR / "tickets.db"))
MEMORY_DB = Path(os.getenv("MEMORY_DB", DATA_DIR / "memory.db"))
CHECKPOINT_DB = Path(os.getenv("CHECKPOINT_DB", DATA_DIR / "checkpoints.db"))
SKILLS_DIR = ROOT / "skills"

# vLLM menyediakan endpoint yang kompatibel dengan OpenAI.
VLLM_BASE_URL = os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1")
VLLM_API_KEY = os.getenv("VLLM_API_KEY", "EMPTY")
MODEL_NAME = os.getenv("MODEL_NAME", "Qwen/Qwen2.5-7B-Instruct")
# Field tambahan untuk setiap permintaan model, dalam JSON. Contoh untuk Qwen3 tanpa mode thinking:
# LLM_EXTRA_BODY={"chat_template_kwargs": {"enable_thinking": false}}
LLM_EXTRA_BODY = json.loads(os.getenv("LLM_EXTRA_BODY") or "null")

EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-m3")
RERANK_MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-v2-m3")

# Token yang hanya dimiliki admin IT. Server MCP menolak aksi berisiko tanpa token ini.
DEFAULT_ADMIN_APPROVAL_TOKEN = "ganti-token-ini"  # nilai di .env.example; server MCP menolak menyala dengannya
ADMIN_APPROVAL_TOKEN = os.getenv("ADMIN_APPROVAL_TOKEN", DEFAULT_ADMIN_APPROVAL_TOKEN)

# Langfuse membaca LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL dari environment (LANGFUSE_HOST lama tetap dibaca).
LANGFUSE_ENABLED = bool(os.getenv("LANGFUSE_PUBLIC_KEY"))
ALERT_LATENCY_SECONDS = float(os.getenv("ALERT_LATENCY_SECONDS", "20"))
ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL", "")

# Folder hasil ukur. Testing lokal memakai folder lain supaya tidak tercampur dengan angka RunPod.
RESULTS_DIR = Path(os.getenv("RESULTS_DIR", ROOT / "results"))
if not RESULTS_DIR.is_absolute():
    RESULTS_DIR = ROOT / RESULTS_DIR
# Tag lingkungan untuk trace Langfuse, misalnya "runpod" atau "local".
RUN_ENV = os.getenv("RUN_ENV", "runpod")
