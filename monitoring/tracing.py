"""Integrasi Langfuse: callback tracing dan masking data rahasia."""
from __future__ import annotations

import re

import config

_SECRET_RE = re.compile(r"(approval_token|token|password)(['\"]?\s*[:=]\s*['\"]?)[^'\",}\s]+", re.IGNORECASE)


def _mask(data, **kwargs):
    """Dipanggil Langfuse untuk setiap input/output sebelum dikirim. Token persetujuan tidak boleh masuk trace."""
    if isinstance(data, str):
        masked = _SECRET_RE.sub(r"\1\2***", data)
        return masked.replace(config.ADMIN_APPROVAL_TOKEN, "***") if config.ADMIN_APPROVAL_TOKEN else masked
    if isinstance(data, dict):
        return {k: ("***" if "token" in str(k).lower() else _mask(v)) for k, v in data.items()}
    if isinstance(data, list):
        return [_mask(v) for v in data]
    return data


_client = None


def get_client():
    global _client
    if _client is None and config.LANGFUSE_ENABLED:
        from langfuse import Langfuse

        _client = Langfuse(mask=_mask)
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
