import pytest

import config
from monitoring import tracing


def test_run_config_tags_traces_with_the_run_environment(monkeypatch):
    monkeypatch.setattr(config, "RUN_ENV", "local")

    cfg = tracing.run_config("U003", "thread-1", tags=["eval"])

    assert cfg["metadata"]["langfuse_tags"] == ["eval", "local"]
    assert cfg["configurable"] == {"thread_id": "thread-1", "user_id": "U003"}


CHAT = "Saya U003, NIK 20240003, nomor HP berakhiran 1111. Saya lupa password."


def test_nik_and_phone_digits_typed_in_chat_are_masked_before_tracing():
    masked = tracing.mask_sensitive(CHAT)

    assert "20240003" not in masked
    assert "1111" not in masked
    assert "U003" in masked and "lupa password" in masked


def test_identity_fields_in_tool_arguments_are_masked():
    masked = tracing.mask_sensitive({"user_id": "U003", "nik": "20240003", "phone_last4": "1111"})

    assert masked == {"user_id": "U003", "nik": "***", "phone_last4": "***"}


def test_identity_fields_inside_serialized_tool_calls_are_masked():
    masked = tracing.mask_sensitive('{"nik": "20240003", "phone_last4": "1111", "ticket_id": "TKT-0001"}')

    assert "20240003" not in masked and "1111" not in masked
    assert "TKT-0001" in masked


def test_approval_token_is_still_masked():
    masked = tracing.mask_sensitive({"messages": [f"token={config.ADMIN_APPROVAL_TOKEN}"], "approval_token": "x"})

    assert config.ADMIN_APPROVAL_TOKEN not in str(masked)
    assert masked["approval_token"] == "***"


def test_identity_data_inside_langgraph_message_tuples_is_masked():
    masked = tracing.mask_sensitive({"messages": [("user", CHAT)]})

    assert "20240003" not in str(masked) and "1111" not in str(masked)
    assert "lupa password" in str(masked)


def test_identity_data_inside_langchain_message_objects_is_masked():
    from langchain_core.messages import AIMessage, HumanMessage

    masked = tracing.mask_sensitive({"messages": [HumanMessage(CHAT), AIMessage("NIK Anda 20240003 sudah dicek.")]})

    text = str(masked)
    assert "20240003" not in text and "berakhiran 1111" not in text
    assert "lupa password" in text


def test_base_url_prefers_langfuse_base_url_and_falls_back_to_the_old_host(monkeypatch):
    monkeypatch.setenv("LANGFUSE_HOST", "https://jp.cloud.langfuse.com/")
    monkeypatch.delenv("LANGFUSE_BASE_URL", raising=False)
    assert tracing.base_url() == "https://jp.cloud.langfuse.com"

    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://us.cloud.langfuse.com")
    assert tracing.base_url() == "https://us.cloud.langfuse.com"


@pytest.mark.parametrize("text", ["NIK saya 20240003, HP 1111", "no telp 1111", "nomor 1111", "1111", " 1111 "])
def test_phone_digits_after_a_keyword_or_as_a_bare_reply_are_masked(text):
    assert "1111" not in tracing.mask_sensitive(text)


def test_other_four_digit_numbers_stay_readable():
    text = "Nomor tiket TKT-0001 dari 2026, nomor port 8080 gagal"

    assert tracing.mask_sensitive(text) == text
