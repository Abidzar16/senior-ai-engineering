"""Konfigurasi bersama. Semua nilai dibaca dari environment atau file .env."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).parent / ".env")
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

EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-m3")
RERANK_MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-v2-m3")

# Token yang hanya dimiliki admin IT. Server MCP menolak aksi berisiko tanpa token ini.
ADMIN_APPROVAL_TOKEN = os.getenv("ADMIN_APPROVAL_TOKEN", "ganti-token-ini")

# Langfuse membaca LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_HOST dari environment.
LANGFUSE_ENABLED = bool(os.getenv("LANGFUSE_PUBLIC_KEY"))
ALERT_LATENCY_SECONDS = float(os.getenv("ALERT_LATENCY_SECONDS", "20"))
ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL", "")
