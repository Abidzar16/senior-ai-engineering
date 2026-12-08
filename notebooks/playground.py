"""Playground Marimo untuk testing lokal agen helpdesk. Hanya untuk development, bukan untuk angka laporan.

Jalankan dari root repo:
    marimo edit notebooks/playground.py

File env dipilih dengan ENV_FILE (default .env.local-nim). Trace Langfuse diberi tag "local".
"""
import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Helpdesk IT - playground lokal")


@app.cell
def _():
    import json
    import os
    import sys
    import time
    import uuid
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path

    import marimo as mo

    ROOT = Path(__file__).resolve().parent.parent
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    # Harus diset sebelum import config: memilih file env dan memisahkan hasil lokal dari angka RunPod.
    os.environ.setdefault("ENV_FILE", ".env.local-nim")
    os.environ.setdefault("RUN_ENV", "local")
    os.environ.setdefault("RESULTS_DIR", "results-local")

    from dotenv import dotenv_values
    from langchain_core.messages import AIMessage
    from langchain_openai import ChatOpenAI
    from langgraph.types import Command

    import config
    from agent.graph import build_graph
    from monitoring.tracing import flush, run_config

    # Graph dijalankan di thread terpisah. Tool MCP memanggil asyncio.run(), yang gagal
    # jika dijalankan di dalam event loop milik kernel Marimo.
    executor = ThreadPoolExecutor(max_workers=1)
    return (AIMessage, ChatOpenAI, Command, ROOT, build_graph, config, dotenv_values, executor, flush, json, mo,
            os, run_config, time, uuid)


@app.cell
def _(mo):
    mo.md("""
# Helpdesk IT: playground lokal

Pilih backend model, lalu kirim pesan. Saat agen meminta reset password, form persetujuan admin
muncul di bawah chat. Hasil dari notebook ini **bukan** angka laporan. Angka laporan diambil di RunPod.
""")
    return


@app.cell
def _(ROOT, mo):
    _files = sorted(p.name for p in ROOT.glob(".env.local-*"))
    backend = mo.ui.dropdown(options=_files or [".env"], value=(_files or [".env"])[0], label="Backend (file env)")
    user = mo.ui.dropdown(options=[f"U{i:03d}" for i in range(1, 16)], value="U003", label="Pengguna yang login")
    new_thread = mo.ui.button(label="Percakapan baru", value=0, on_click=lambda v: v + 1)
    mo.hstack([backend, user, new_thread], justify="start", gap=2)
    return backend, new_thread, user


@app.cell
def _(ChatOpenAI, ROOT, backend, build_graph, config, dotenv_values, json, mo, new_thread, user, uuid):
    _env = dotenv_values(ROOT / backend.value)
    _missing = [k for k in ("VLLM_BASE_URL", "MODEL_NAME") if not _env.get(k)]
    mo.stop(bool(_missing), mo.callout(f"{backend.value} belum berisi {', '.join(_missing)}.", kind="danger"))
    mo.stop(not _env.get("VLLM_API_KEY"),
            mo.callout(f"Isi VLLM_API_KEY di {backend.value} dulu, lalu jalankan ulang sel ini.", kind="warn"))

    llm = ChatOpenAI(base_url=_env["VLLM_BASE_URL"], api_key=_env["VLLM_API_KEY"], model=_env["MODEL_NAME"],
                     temperature=0, timeout=120, max_retries=6,
                     extra_body=json.loads(_env.get("LLM_EXTRA_BODY") or "null"))
    graph = build_graph(checkpoint_path=config.DATA_DIR / "notebook_checkpoints.db", llm=llm)
    thread_id = f"notebook-{new_thread.value}-{uuid.uuid4().hex[:6]}"
    model_name, user_id = _env["MODEL_NAME"], user.value
    mo.md(f"Model `{model_name}` di `{_env['VLLM_BASE_URL']}` · pengguna `{user_id}` · thread `{thread_id}`")
    return graph, model_name, thread_id, user_id


@app.cell
def _(graph, mo, thread_id):
    # State UI. Dibuat ulang setiap graph atau thread berganti.
    _ = (graph, thread_id)
    get_turns, set_turns = mo.state([])
    get_pending, set_pending = mo.state(None)
    return get_pending, get_turns, set_pending, set_turns


@app.cell
def _(AIMessage, executor, flush, graph, run_config, thread_id, time, user_id):
    def run_turn(payload, label: str) -> dict:
        """Satu langkah graph: kirim pesan atau lanjutkan setelah persetujuan. Mengembalikan ringkasan giliran."""
        cfg = run_config(user_id, thread_id, tags=["notebook"])
        before = len(graph.get_state(cfg).values.get("messages", []))
        t0 = time.perf_counter()
        result = executor.submit(graph.invoke, payload, cfg).result()
        latency = round(time.perf_counter() - t0, 2)
        flush()
        new = result["messages"][before:]
        tools = [{"tool": tc["name"], "argumen": str(tc["args"])}
                 for m in new if isinstance(m, AIMessage) for tc in m.tool_calls]
        interrupts = result.get("__interrupt__") or []
        return {"input": label, "answer": "" if interrupts else result["messages"][-1].content,
                "tools": tools, "latency_s": latency, "pending": interrupts[0].value if interrupts else None}
    return (run_turn,)


@app.cell
def _(get_pending, get_turns, mo, run_turn, set_pending, set_turns):
    def _send(value):
        text = (value or "").strip()
        if not text or get_pending():
            return
        turn = run_turn({"messages": [("user", text)]}, text)
        set_turns(get_turns() + [turn])
        set_pending(turn["pending"])

    message = mo.ui.text_area(placeholder="Contoh: VPN saya macet di 98%, apa yang harus saya lakukan?", full_width=True)
    message_form = message.form(submit_button_label="Kirim", clear_on_submit=True, on_change=_send,
                                loading=True)
    message_form
    return


@app.cell
def _(Command, get_pending, get_turns, mo, run_turn, set_pending, set_turns):
    _pending = get_pending()
    mo.stop(_pending is None)

    def _decide(value):
        if not value:
            return
        decision = ({"approved": True, "admin": value["admin"] or "admin", "token": value["token"]}
                    if value["approve"] else {"approved": False, "reason": value["reason"]})
        label = f"[admin {'menyetujui' if value['approve'] else 'menolak'}]"
        turn = run_turn(Command(resume=decision), label)
        set_turns(get_turns() + [turn])
        set_pending(turn["pending"])

    approval = mo.ui.dictionary({
        "approve": mo.ui.checkbox(label="Setujui"),
        "admin": mo.ui.text(label="Nama admin"),
        "token": mo.ui.text(kind="password", label="Token persetujuan (ADMIN_APPROVAL_TOKEN)"),
        "reason": mo.ui.text(label="Alasan jika ditolak"),
    }).form(submit_button_label="Kirim keputusan", on_change=_decide, loading=True)
    mo.vstack([
        mo.callout(mo.md(f"**Persetujuan admin IT dibutuhkan.** {_pending.get('question', '')}"), kind="warn"),
        approval,
    ])
    return


@app.cell
def _(get_turns, mo):
    _blocks = []
    for _i, _t in enumerate(get_turns(), start=1):
        _parts = [mo.md(f"**{_i}. Anda:** {_t['input']}  \n_{_t['latency_s']} detik_")]
        if _t["tools"]:
            _parts.append(mo.ui.table(_t["tools"], selection=None, label="Tool yang dipanggil"))
        if _t["answer"]:
            _parts.append(mo.md(f"**Agen:** {_t['answer']}"))
        elif _t["pending"]:
            _parts.append(mo.md("_Menunggu persetujuan admin._"))
        _blocks.append(mo.vstack(_parts))
    mo.vstack(_blocks or [mo.md("_Belum ada pesan._")], gap=1.5)
    return


if __name__ == "__main__":
    app.run()
