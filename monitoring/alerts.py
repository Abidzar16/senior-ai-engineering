"""Pemeriksa peringatan berbasis data trace Langfuse.

Jalankan berkala (misalnya cron tiap 5 menit) dari root repo:
    python -m monitoring.alerts --minutes 15

Aturan peringatan:
1. LATENSI_TINGGI: trace dengan latensi di atas ALERT_LATENCY_SECONDS.
2. ERROR_RATE: lebih dari 20% trace dalam jendela waktu berisi observasi level ERROR.
3. AKSI_BERISIKO: ada trace yang memanggil tool reset_password (untuk ditinjau manusia).

Peringatan dicetak ke konsol, ditulis ke results/alerts.jsonl, dan dikirim ke ALERT_WEBHOOK_URL jika diisi
(misalnya webhook Slack, Discord, atau Teams).
Langfuse juga punya fitur alert/webhook bawaan di UI. Skrip ini dipakai supaya aturannya tercatat di repo
dan bisa diuji ulang.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone

import requests

import config
from monitoring.tracing import get_client


def check(minutes: int) -> list[dict]:
    client = get_client()
    if not client:
        raise SystemExit("Langfuse belum dikonfigurasi. Isi LANGFUSE_PUBLIC_KEY dan LANGFUSE_SECRET_KEY di .env.")
    since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    traces = client.api.trace.list(from_timestamp=since, limit=100).data
    alerts = []

    for t in traces:
        if t.latency and t.latency > config.ALERT_LATENCY_SECONDS:
            alerts.append({"rule": "LATENSI_TINGGI", "trace_id": t.id,
                           "detail": f"latensi {t.latency:.1f}s > {config.ALERT_LATENCY_SECONDS}s"})

    if traces:
        errors = client.api.observations.get_many(from_start_time=since, level="ERROR", limit=100).data
        err_traces = {o.trace_id for o in errors}
        rate = len(err_traces) / len(traces)
        if rate > 0.2:
            alerts.append({"rule": "ERROR_RATE", "trace_id": None, "detail": f"{rate:.0%} trace berisi error"})

    risky = client.api.observations.get_many(from_start_time=since, name="reset_password", limit=100).data
    for o in risky:
        alerts.append({"rule": "AKSI_BERISIKO", "trace_id": o.trace_id, "detail": "tool reset_password dipanggil"})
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
