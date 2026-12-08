"""Chat CLI untuk agen helpdesk.

Contoh:
    python -m agent.run --user U003 --thread demo-1
    python -m agent.run --user U003 --thread demo-1 --resume   # lanjutkan thread setelah crash

Saat agen meminta persetujuan reset password, CLI berperan sebagai admin IT:
admin memasukkan nama dan token persetujuan. Agen sendiri tidak pernah memegang token.
"""
from __future__ import annotations

import argparse
import getpass

from langgraph.types import Command

from agent.graph import build_graph
from monitoring.tracing import flush, run_config


def ask_admin(payload: dict) -> dict:
    print("\n=== PERSETUJUAN ADMIN IT DIBUTUHKAN ===")
    print(payload.get("question"))
    if input("Setujui? (y/n): ").strip().lower() != "y":
        return {"approved": False, "reason": input("Alasan penolakan: ").strip()}
    return {"approved": True, "admin": input("Nama admin: ").strip() or "admin",
            "token": getpass.getpass("Token persetujuan: ")}


def drive(graph, payload, cfg) -> None:
    """Jalankan graph sampai selesai, termasuk melayani interrupt persetujuan."""
    while True:
        result = graph.invoke(payload, cfg)
        interrupts = result.get("__interrupt__") or []
        if not interrupts:
            print(f"\nAgen: {result['messages'][-1].content}\n")
            return
        payload = Command(resume=ask_admin(interrupts[0].value))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True, help="user_id pengguna yang login, misalnya U003")
    ap.add_argument("--thread", required=True, help="ID percakapan untuk checkpoint")
    ap.add_argument("--resume", action="store_true", help="Lanjutkan langkah yang tertunda di thread ini")
    args = ap.parse_args()

    graph = build_graph()
    cfg = run_config(args.user, args.thread)

    if args.resume:
        state = graph.get_state(cfg)
        print(f"Melanjutkan thread {args.thread}. Langkah berikutnya: {state.next or '(tidak ada)'}")
        pending = [i for t in state.tasks for i in t.interrupts]
        if pending:
            drive(graph, Command(resume=ask_admin(pending[0].value)), cfg)
        elif state.next:
            drive(graph, None, cfg)

    print("Ketik pesan. Ketik 'keluar' untuk berhenti.")
    try:
        while (text := input("Anda: ").strip()).lower() not in {"keluar", "exit"}:
            if text:
                drive(graph, {"messages": [("user", text)]}, cfg)
    finally:
        flush()


if __name__ == "__main__":
    main()
