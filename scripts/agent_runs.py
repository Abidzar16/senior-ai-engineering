"""Uji keandalan agen.

1. Empat run berturut-turut dengan skenario yang sama:
       python -m scripts.agent_runs repeat
2. Uji crash lalu resume (dua proses terpisah):
       python -m scripts.agent_runs crash    # berhenti di titik persetujuan, lalu proses dimatikan paksa
       python -m scripts.agent_runs resume   # proses baru melanjutkan dari checkpoint

Hasil ditulis ke results/agent_runs.json dan results/crash_resume.json.
"""
import json
import os
import sqlite3
import sys
import time

from langchain_core.messages import AIMessage
from langgraph.types import Command

import config
from agent.graph import build_graph
from monitoring.tracing import flush, run_config

REPEAT_PROMPT = "VPN saya macet di 98%. Saya sudah coba flushdns tapi tetap gagal. Tolong buatkan tiket."
CRASH_PROMPT = "Saya U003, NIK 20240003, nomor HP berakhiran 1111. Saya lupa password, tolong reset password saya."
CRASH_THREAD = "crash-test"
RESULTS = config.RESULTS_DIR


def _tool_calls(messages):
    return [tc["name"] for m in messages if isinstance(m, AIMessage) for tc in m.tool_calls]


def _ticket_count():
    with sqlite3.connect(config.TICKETS_DB) as c:
        return c.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]


def repeat():
    graph = build_graph()
    rows = []
    for i in range(1, 5):
        cfg = run_config("U001", f"repeat-{int(time.time())}-{i}", tags=["agent-runs"])
        before = _ticket_count()
        t0 = time.perf_counter()
        res = graph.invoke({"messages": [("user", REPEAT_PROMPT)]}, cfg)
        answer = res["messages"][-1].content or ""
        tools = _tool_calls(res["messages"])
        rows.append({
            "run": i, "latency_s": round(time.perf_counter() - t0, 2), "tools": tools,
            "searched_kb": "search_kb" in tools, "ticket_created": _ticket_count() - before,
            "cited": ".md" in answer, "success": "search_kb" in tools and _ticket_count() - before == 1,
            "answer": answer[:300],
        })
        print(f"run {i}: {rows[-1]['latency_s']}s tools={tools} sukses={rows[-1]['success']}")
    flush()
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "agent_runs.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{sum(r['success'] for r in rows)}/4 run sukses")


def crash():
    graph = build_graph()
    cfg = run_config("U003", CRASH_THREAD, tags=["crash-test"])
    before = _ticket_count()
    res = graph.invoke({"messages": [("user", CRASH_PROMPT)]}, cfg)
    state = graph.get_state(cfg)
    info = {"phase": "crash", "interrupted": bool(res.get("__interrupt__")), "next": list(state.next),
            "messages_saved": len(state.values["messages"]), "tickets_created": _ticket_count() - before,
            "tools_before_crash": _tool_calls(state.values["messages"])}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "crash_resume.json").write_text(json.dumps([info], indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, indent=2, ensure_ascii=False))
    flush()
    print("Mematikan proses secara paksa (simulasi crash)...")
    os._exit(1)


def resume():
    graph = build_graph()  # proses baru, objek graph baru, hanya checkpoint SQLite yang sama
    cfg = run_config("U003", CRASH_THREAD, tags=["crash-test"])
    state = graph.get_state(cfg)
    pending = [i for t in state.tasks for i in t.interrupts]
    before = _ticket_count()
    print(f"State dipulihkan: {len(state.values.get('messages', []))} pesan, next={state.next}, interrupt={len(pending)}")
    res = graph.invoke(Command(resume={"approved": True, "admin": "admin-uji", "token": config.ADMIN_APPROVAL_TOKEN}), cfg)
    info = {"phase": "resume", "restored_messages": len(state.values.get("messages", [])),
            "pending_interrupts": len(pending), "new_tickets_after_resume": _ticket_count() - before,
            "final_answer": res["messages"][-1].content[:300]}
    path = RESULTS / "crash_resume.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    path.write_text(json.dumps(data + [info], indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, indent=2, ensure_ascii=False))
    print("Resume benar jika new_tickets_after_resume = 0 (langkah lama tidak diulang).")
    flush()


if __name__ == "__main__":
    {"repeat": repeat, "crash": crash, "resume": resume}[sys.argv[1] if len(sys.argv) > 1 else "repeat"]()
