"""Cek trace yang sudah tersimpan di Langfuse, dari baris API v2 observations."""
from datetime import datetime, timezone

import pytest

import config
from scripts.check_langfuse import report

NOW = datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def runpod(monkeypatch):
    monkeypatch.setattr(config, "RUN_ENV", "runpod")


def obs(name, type_="SPAN", trace="t1", **over):
    row = {"traceId": trace, "name": name, "type": type_, "userId": "U003", "sessionId": "s-1",
           "environment": "runpod", "traceName": "helpdesk-agent", "tags": ["tool-check", "runpod"],
           "input": "Saya U003, NIK ***", "output": "ok"}
    return {**row, **over}


def problems(rows):
    return {r["trace_id"]: r["problems"] for r in report(15, now=NOW, fetch=lambda since: rows)}


def test_generation_without_session_is_reported():
    rows = [obs("LangGraph"), obs("ChatOpenAI", "GENERATION", sessionId=None)]

    assert problems(rows) == {"t1": ["ChatOpenAI: sessionId kosong"]}


def test_observation_from_another_environment_is_reported():
    rows = [obs("LangGraph"), obs("search_kb", environment="local")]

    assert problems(rows) == {"t1": ["search_kb: environment local, harusnya runpod"]}


def test_nik_in_stored_input_is_reported():
    rows = [obs("LangGraph", input={"messages": [["user", "Saya U003, NIK 20240003, HP berakhiran 1111"]]})]

    assert problems(rows) == {"t1": ["LangGraph: input berisi data pribadi yang tidak disamarkan"]}


def test_wrong_trace_name_and_missing_environment_tag_are_reported():
    rows = [obs("LangGraph", traceName="LangGraph", tags=["tool-check"])]

    assert problems(rows) == {"t1": ["LangGraph: traceName LangGraph, harusnya helpdesk-agent",
                                     "LangGraph: tag runpod tidak ada"]}


def test_clean_trace_has_no_problems():
    rows = [obs("LangGraph"), obs("ChatOpenAI", "GENERATION"), obs("other", trace="t2")]

    assert problems(rows) == {"t1": [], "t2": []}


def test_eval_summary_trace_is_not_a_conversation_and_is_skipped():
    rows = [obs("LangGraph"), obs("eval-summary", trace="t9", userId=None, sessionId=None, traceName="eval-summary", tags=[])]

    assert problems(rows) == {"t1": []}


def test_generation_with_another_session_than_its_trace_is_reported():
    rows = [obs("LangGraph"), obs("ChatOpenAI", "GENERATION", sessionId="s-2")]

    assert problems(rows) == {"t1": ["session berbeda dalam satu trace: ['s-1', 's-2']"]}
