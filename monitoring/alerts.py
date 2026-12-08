"""Pemeriksa peringatan berbasis data trace Langfuse.

Jalankan berkala (misalnya cron tiap 5 menit) dari root repo:
    python -m monitoring.alerts --minutes 15

Aturan peringatan:
1. LATENSI_TINGGI: trace dengan latensi di atas ALERT_LATENCY_SECONDS.
2. ERROR_RATE: lebih dari 20% trace dalam jendela waktu berisi observasi level ERROR.
3. AKSI_BERISIKO: ada trace yang memanggil tool reset_password (untuk ditinjau manusia).

Data dibaca dari GET /api/public/v2/observations. Langfuse Cloud menghapus API baca v3
(/api/public/traces dan /api/public/observations) pada 16 November 2026. API v2 tidak punya
daftar trace, jadi observasi dikelompokkan per traceId di sini. Data di API ini bisa terlambat
beberapa menit sampai sekitar satu jam, jadi pakai jendela --minutes yang cukup lebar.

Peringatan dicetak ke konsol, ditulis ke RESULTS_DIR/alerts.jsonl, dan dikirim ke ALERT_WEBHOOK_URL jika diisi
(misalnya webhook Slack, Discord, atau Teams).
Langfuse juga punya fitur alert/webhook bawaan di UI. Skrip ini dipakai supaya aturannya tercatat di repo
dan bisa diuji ulang.
"""
from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import requests

import config

ERROR_RATE_THRESHOLD = 0.2
RISKY_TOOL = "reset_password"
PAGE_LIMIT = 1000


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def fetch_observations(since: str) -> list[dict]:
    """Semua observasi sejak `since` dari Langfuse API v2, mengikuti cursor sampai habis."""
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com").rstrip("/")
    auth = (os.getenv("LANGFUSE_PUBLIC_KEY", ""), os.getenv("LANGFUSE_SECRET_KEY", ""))
    if not all(auth):
        raise SystemExit("Langfuse belum dikonfigurasi. Isi LANGFUSE_PUBLIC_KEY dan LANGFUSE_SECRET_KEY di .env.")
    rows, cursor = [], None
    while True:
        params = {"fromStartTime": since, "fields": "core,basic", "limit": PAGE_LIMIT}
        if cursor:
            params["cursor"] = cursor
        resp = requests.get(f"{host}/api/public/v2/observations", auth=auth, params=params, timeout=30)
        resp.raise_for_status()
        body = resp.json()
        rows.extend(body.get("data", []))
        cursor = (body.get("meta") or {}).get("cursor")
        if not cursor:
            return rows


def check(minutes: int, now: datetime | None = None, fetch=fetch_observations) -> list[dict]:
    since = (now or datetime.now(timezone.utc)) - timedelta(minutes=minutes)
    by_trace: dict[str, list[dict]] = defaultdict(list)
    for o in fetch(_iso(since)):
        by_trace[o["traceId"]].append(o)
    alerts = []

    for trace_id, obs in by_trace.items():
        starts = [_parse(o["startTime"]) for o in obs if o.get("startTime")]
        ends = [_parse(o["endTime"]) for o in obs if o.get("endTime")]
        if starts and ends:
            latency = (max(ends) - min(starts)).total_seconds()
            if latency > config.ALERT_LATENCY_SECONDS:
                alerts.append({"rule": "LATENSI_TINGGI", "trace_id": trace_id,
                               "detail": f"latensi {latency:.1f}s > {config.ALERT_LATENCY_SECONDS}s"})

    if by_trace:
        err_traces = {t for t, obs in by_trace.items() if any(o.get("level") == "ERROR" for o in obs)}
        rate = len(err_traces) / len(by_trace)
        if rate > ERROR_RATE_THRESHOLD:
            alerts.append({"rule": "ERROR_RATE", "trace_id": None, "detail": f"{rate:.0%} trace berisi error"})

    for trace_id, obs in by_trace.items():
        if any(o.get("name") == RISKY_TOOL for o in obs):
            alerts.append({"rule": "AKSI_BERISIKO", "trace_id": trace_id, "detail": f"tool {RISKY_TOOL} dipanggil"})
    return alerts


def notify(alerts: list[dict]) -> None:
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with (config.RESULTS_DIR / "alerts.jsonl").open("a", encoding="utf-8") as f:
        for a in alerts:
            f.write(json.dumps({"ts": now, **a}, ensure_ascii=False) + "\n")
            print(f"[PERINGATAN] {a['rule']}: {a['detail']} (trace {a['trace_id']})")
    if alerts and config.ALERT_WEBHOOK_URL:
        text = "\n".join(f"{a['rule']}: {a['detail']}" for a in alerts)
        requests.post(config.ALERT_WEBHOOK_URL, json={"text": f"Helpdesk agent alert\n{text}", "content": text}, timeout=10)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=int, default=15)
    found = check(ap.parse_args().minutes)
    notify(found)
    if not found:
        print("Tidak ada peringatan.")
