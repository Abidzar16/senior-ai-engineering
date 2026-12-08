"""Integrasi Langfuse: callback tracing dan masking data rahasia."""
from __future__ import annotations

import os
import re

import config

_SECRET_RE = re.compile(
    r"\b(approval_token|token|password|nik|phone_last4)(['\"]?\s*[:=]\s*['\"]?)[^'\",}\s]+", re.IGNORECASE
)
# Data identitas yang diketik pengguna di chat: NIK (deret angka panjang) dan 4 digit terakhir HP.
_LONG_NUMBER_RE = re.compile(r"\d{6,}")
# shortcut: kalimat bebas tanpa kata kunci ("angkanya 1111 ya") tetap lolos; tambah kata kunci jika muncul di trace.
_PHONE_TAIL_RE = re.compile(
    # "nomor" hanya jika langsung diikuti angka, supaya "nomor port 8080" tetap terbaca.
    r"(\b(?:berakhiran|akhiran|digit terakhir|hp|telp|telepon)\D{0,20}?|\bnomor[\s:]*)(?<![-\d])\d{4}\b",
    re.IGNORECASE,
)
_BARE_PHONE_TAIL_RE = re.compile(r"\s*\d{4}\s*")  # balasan yang isinya hanya 4 digit, misalnya "1111"
_SENSITIVE_KEYS = ("token", "nik", "phone")


def mask_sensitive(data, **kwargs):
    """Dipanggil Langfuse untuk setiap input/output sebelum dikirim.

    Token persetujuan, NIK, dan 4 digit terakhir HP tidak boleh masuk trace.
    """
    if isinstance(data, str):
        masked = _SECRET_RE.sub(r"\1\2***", data)
        masked = _PHONE_TAIL_RE.sub(r"\1***", _LONG_NUMBER_RE.sub("***", masked))
        masked = "***" if _BARE_PHONE_TAIL_RE.fullmatch(masked) else masked
        return masked.replace(config.ADMIN_APPROVAL_TOKEN, "***") if config.ADMIN_APPROVAL_TOKEN else masked
    if isinstance(data, dict):
        return {k: ("***" if any(s in str(k).lower() for s in _SENSITIVE_KEYS) else mask_sensitive(v))
                for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        # LangGraph mengirim pesan sebagai tuple, misalnya ("user", "teks").
        return type(data)(mask_sensitive(v) for v in data)
    if hasattr(data, "model_dump"):
        # Objek pydantic, termasuk HumanMessage dan AIMessage dari LangChain. Isinya bisa
        # memuat NIK di content, tool_calls, atau additional_kwargs, jadi semuanya ikut disamarkan.
        return mask_sensitive(data.model_dump())
    return data


TRACE_NAME = "helpdesk-agent"
_client = None


def base_url() -> str:
    """LANGFUSE_BASE_URL dipakai SDK v5. LANGFUSE_HOST masih dibaca untuk file .env lama."""
    return (os.getenv("LANGFUSE_BASE_URL") or os.getenv("LANGFUSE_HOST") or "https://cloud.langfuse.com").rstrip("/")


def make_client(span_exporter=None):
    """Client Langfuse SDK v5. span_exporter hanya untuk tes (misalnya ekspor ke memori)."""
    from langfuse import Langfuse

    return Langfuse(
        public_key=os.getenv("LANGFUSE_PUBLIC_KEY"), secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
        base_url=base_url(), mask=mask_sensitive, environment=config.RUN_ENV, span_exporter=span_exporter,
    )


def get_client():
    global _client
    if _client is None and config.LANGFUSE_ENABLED:
        _client = make_client()
    return _client


def langfuse_callbacks() -> list:
    if not get_client():
        return []
    from langfuse.langchain import CallbackHandler

    return [CallbackHandler(public_key=os.getenv("LANGFUSE_PUBLIC_KEY"))]


def run_config(user_id: str, thread_id: str, tags: list[str] | None = None) -> dict:
    """RunnableConfig untuk graph: thread untuk checkpoint, user, dan atribut trace Langfuse.

    CallbackHandler membaca kunci langfuse_* dari root run LangGraph dan meneruskannya ke semua
    observasi anak, termasuk generation yang menanggung biaya.
    """
    return {
        "configurable": {"thread_id": thread_id, "user_id": user_id},
        "callbacks": langfuse_callbacks(),
        "metadata": {
            "langfuse_user_id": user_id,
            "langfuse_session_id": thread_id,
            "langfuse_tags": [*(tags or ["helpdesk"]), config.RUN_ENV],
            "langfuse_trace_name": TRACE_NAME,
        },
    }


def flush() -> None:
    if get_client():
        get_client().flush()
