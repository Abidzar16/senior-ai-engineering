"""Cek trace yang sudah tersimpan di Langfuse setelah smoke test.

Jalankan dari root repo setelah python -m evals.tool_calling_check:
    python -m scripts.check_langfuse --minutes 30

Setiap observasi harus punya user, session, environment, trace name, dan tag yang sama dengan
trace-nya, dan input/output tidak boleh berisi NIK atau nomor HP. Kode keluar 1 jika ada masalah.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

import config
from monitoring.alerts import _iso, fetch_observations
from monitoring.tracing import TRACE_NAME, mask_sensitive

REQUIRED_IDS = ("userId", "sessionId")


def report(minutes: int, now: datetime | None = None, fetch=None) -> list[dict]:
    since = (now or datetime.now(timezone.utc)) - timedelta(minutes=minutes)
    fetch = fetch or (lambda s: fetch_observations(s, fields="core,basic,io,trace_context"))
    by_trace: dict[str, list[dict]] = defaultdict(list)
    for o in fetch(_iso(since)):
        by_trace[o["traceId"]].append(o)
    # eval-summary adalah hasil eval, bukan percakapan, jadi tidak punya user atau session.
    by_trace = {t: obs for t, obs in by_trace.items() if not any(o["name"] == "eval-summary" for o in obs)}
    out = []
    for trace_id, obs in by_trace.items():
        found = [f"{o['name']}: {f} kosong" for o in obs for f in REQUIRED_IDS if not o.get(f)]
        found += [f"{o['name']}: environment {o.get('environment')}, harusnya {config.RUN_ENV}"
                  for o in obs if o.get("environment") != config.RUN_ENV]
        found += [f"{o['name']}: traceName {o.get('traceName')}, harusnya {TRACE_NAME}"
                  for o in obs if o.get("traceName") != TRACE_NAME]
        found += [f"{o['name']}: tag {config.RUN_ENV} tidak ada" for o in obs if config.RUN_ENV not in (o.get("tags") or [])]
        # Data yang sudah disamarkan tidak berubah jika disamarkan lagi.
        found += [f"{o['name']}: {k} berisi data pribadi yang tidak disamarkan"
                  for o in obs for k in ("input", "output") if mask_sensitive(o.get(k)) != o.get(k)]
        sessions = sorted({o["sessionId"] for o in obs if o.get("sessionId")})
        if len(sessions) > 1:
            found.append(f"session berbeda dalam satu trace: {sessions}")
        out.append({"trace_id": trace_id, "observations": len(obs), "user": obs[0].get("userId"),
                    "session": obs[0].get("sessionId"), "problems": list(dict.fromkeys(found))})
    return out


if __name__ == "__main__":
    import argparse
    import sys

    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=int, default=30)
    traces = report(ap.parse_args().minutes)
    for t in traces:
        print(f"{'OK ' if not t['problems'] else 'X  '} trace {t['trace_id']} ({t['observations']} observasi, "
              f"user {t['user']}, session {t['session']})")
        for p in t["problems"]:
            print(f"     {p}")
    if not traces:
        print("Tidak ada trace. Cek kunci Langfuse di .env, lalu tunggu satu menit dan jalankan lagi.")
    sys.exit(0 if traces and not any(t["problems"] for t in traces) else 1)
