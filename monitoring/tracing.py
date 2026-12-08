"""Integrasi Langfuse: callback tracing dan masking data rahasia."""
from __future__ import annotations

import re

import config

_SECRET_RE = re.compile(
    r"\b(approval_token|token|password|nik|phone_last4)(['\"]?\s*[:=]\s*['\"]?)[^'\",}\s]+", re.IGNORECASE
)
# Data identitas yang diketik pengguna di chat: NIK (deret angka panjang) dan 4 digit terakhir HP.
_LONG_NUMBER_RE = re.compile(r"\d{6,}")
_PHONE_TAIL_RE = re.compile(r"((?:berakhiran|akhiran|digit terakhir)\D{0,20}?)\d{4}\b", re.IGNORECASE)
_SENSITIVE_KEYS = ("token", "nik", "phone")


def mask_sensitive(data, **kwargs):
    """Dipanggil Langfuse untuk setiap input/output sebelum dikirim.

    Token persetujuan, NIK, dan 4 digit terakhir HP tidak boleh masuk trace.
    """
    if isinstance(data, str):
        masked = _SECRET_RE.sub(r"\1\2***", data)
        masked = _PHONE_TAIL_RE.sub(r"\1***", _LONG_NUMBER_RE.sub("***", masked))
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


_client = None


def get_client():
    global _client
    if _client is None and config.LANGFUSE_ENABLED:
        from langfuse import Langfuse

        _client = Langfuse(mask=mask_sensitive)
    return _client


def langfuse_callbacks() -> list:
    if not get_client():
        return []
    from langfuse.langchain import CallbackHandler

    return [CallbackHandler()]


def run_config(user_id: str, thread_id: str, tags: list[str] | None = None) -> dict:
    """RunnableConfig untuk graph: thread untuk checkpoint, user, dan metadata Langfuse."""
    return {
        "configurable": {"thread_id": thread_id, "user_id": user_id},
        "callbacks": langfuse_callbacks(),
        "metadata": {"langfuse_user_id": user_id, "langfuse_session_id": thread_id, "langfuse_tags": [*(tags or ["helpdesk"]), config.RUN_ENV]},
    }


def flush() -> None:
    if get_client():
        get_client().flush()
