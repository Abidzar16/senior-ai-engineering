"""Aturan peringatan dihitung dari baris observation Langfuse API v2 (GET /api/public/v2/observations)."""
from datetime import datetime, timezone

import config
from monitoring.alerts import check

NOW = datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc)


def obs(trace, name, start, end, level="DEFAULT", type_="SPAN"):
    return {"traceId": trace, "name": name, "type": type_, "level": level,
            "startTime": f"2026-12-08T09:{start}Z", "endTime": f"2026-12-08T09:{end}Z"}


def fetch_returning(rows):
    calls = []

    def fetch(since):
        calls.append(since)
        return rows

    fetch.calls = calls
    return fetch


def rules(alerts):
    return sorted((a["rule"], a["trace_id"]) for a in alerts)


def test_trace_slower_than_the_threshold_raises_high_latency(monkeypatch):
    monkeypatch.setattr(config, "ALERT_LATENCY_SECONDS", 20)
    rows = [obs("slow", "LangGraph", "50:00.000", "50:25.000"),
            obs("slow", "ChatOpenAI", "50:01.000", "50:24.000", type_="GENERATION"),
            obs("fast", "LangGraph", "51:00.000", "51:05.000")]

    assert rules(check(15, now=NOW, fetch=fetch_returning(rows))) == [("LATENSI_TINGGI", "slow")]


def test_latency_spans_the_whole_trace_not_one_observation(monkeypatch):
    monkeypatch.setattr(config, "ALERT_LATENCY_SECONDS", 20)
    rows = [obs("t1", "agent", "50:00.000", "50:12.000"),
            obs("t1", "agent", "50:15.000", "50:30.000")]

    assert rules(check(15, now=NOW, fetch=fetch_returning(rows))) == [("LATENSI_TINGGI", "t1")]


def test_more_than_twenty_percent_of_traces_with_errors_raises_error_rate():
    rows = [obs("t1", "LangGraph", "50:00.000", "50:01.000", level="ERROR"),
            obs("t2", "LangGraph", "50:00.000", "50:01.000"),
            obs("t3", "LangGraph", "50:00.000", "50:01.000"),
            obs("t4", "LangGraph", "50:00.000", "50:01.000")]

    assert rules(check(15, now=NOW, fetch=fetch_returning(rows))) == [("ERROR_RATE", None)]


def test_error_rate_at_exactly_twenty_percent_does_not_alert():
    rows = [obs("t1", "LangGraph", "50:00.000", "50:01.000", level="ERROR")]
    rows += [obs(f"t{i}", "LangGraph", "50:00.000", "50:01.000") for i in range(2, 6)]

    assert check(15, now=NOW, fetch=fetch_returning(rows)) == []


def test_reset_password_tool_call_raises_risky_action_once_per_trace():
    rows = [obs("t1", "reset_password", "50:00.000", "50:01.000", type_="TOOL"),
            obs("t1", "reset_password", "50:02.000", "50:03.000", type_="TOOL"),
            obs("t2", "search_kb", "50:00.000", "50:01.000", type_="TOOL")]

    assert rules(check(15, now=NOW, fetch=fetch_returning(rows))) == [("AKSI_BERISIKO", "t1")]


def test_window_starts_the_given_minutes_before_now():
    fetch = fetch_returning([])

    assert check(30, now=NOW, fetch=fetch) == []
    assert fetch.calls == ["2026-12-08T09:30:00Z"]
