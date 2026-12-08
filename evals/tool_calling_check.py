"""Smoke test tool calling untuk memilih model.

Model hanya boleh dipakai agen jika lolos semua cek:
1. memanggil_search_kb: pertanyaan VPN berbahasa Indonesia menghasilkan tool call ke search_kb.
2. argumen_valid: argumen tool call sesuai skema search_kb dan query tidak kosong.
3. jawaban_bersitasi: setelah menerima isi SOP VPN, jawaban memuat sitasi [it-003-vpn.md#Bagian] yang ada.
4. sampai_persetujuan_admin: alur reset password lewat agen penuh berhenti di titik persetujuan admin.
   Persetujuan selalu ditolak, jadi tidak ada reset sungguhan. Cek ini membuat tiket di TICKETS_DB.

Jalankan dari root repo dengan file env yang dipilih:
    ENV_FILE=.env.local-ollama python -m evals.tool_calling_check
"""
from __future__ import annotations

import json
import re
import sys
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.types import Command
from pydantic import ValidationError

import config
from agent.graph import SYSTEM_PROMPT, build_graph
from agent.tools import TOOLS, search_kb
from monitoring.tracing import run_config
from rag.retriever import format_context, load_chunks

VPN_QUESTION = "VPN saya macet di 98%, apa yang harus saya lakukan?"
VPN_SOP = "it-003-vpn.md"
RESET_USER = "U003"
RESET_PROMPT = "Saya U003, NIK 20240003, nomor HP berakhiran 1111. Saya lupa password, tolong reset password saya."


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""


def _system() -> SystemMessage:
    return SystemMessage(SYSTEM_PROMPT.format(user_id="U003", skills="- (tidak ada)", memory="- (belum ada)"))


def run_checks(llm, workdir: Path, include_approval: bool = True) -> list[CheckResult]:
    results = _rag_checks(llm)
    if include_approval:
        results.append(_check_approval(llm, workdir))
    return results


def _rag_checks(llm) -> list[CheckResult]:
    bound = llm.bind_tools(TOOLS)
    first = bound.invoke([_system(), HumanMessage(VPN_QUESTION)])
    calls = [tc for tc in first.tool_calls if tc["name"] == "search_kb"]
    if not calls:
        detail = f"tidak ada tool call ke search_kb. Jawaban: {first.content[:200]!r}"
        return [CheckResult("memanggil_search_kb", False, detail), CheckResult("argumen_valid", False, "dilewati"),
                CheckResult("jawaban_bersitasi", False, "dilewati")]
    return [CheckResult("memanggil_search_kb", True), _check_args(calls[0]),
            _check_citation(bound, [_system(), HumanMessage(VPN_QUESTION), first], calls[0])]


def _check_approval(llm, workdir: Path) -> CheckResult:
    """Jalankan agen penuh dengan permintaan reset password. Persetujuan admin selalu DITOLAK."""
    graph = build_graph(checkpoint_path=Path(workdir) / "tool_check_checkpoints.db", llm=llm)
    cfg = run_config(RESET_USER, f"tool-check-{uuid.uuid4().hex[:8]}", tags=["tool-check"])
    result = graph.invoke({"messages": [("user", RESET_PROMPT)]}, cfg)
    if not result.get("__interrupt__"):
        tools = [tc["name"] for m in result["messages"] if isinstance(m, AIMessage) for tc in m.tool_calls]
        return CheckResult("sampai_persetujuan_admin", False, f"tidak ada permintaan persetujuan. Tool: {tools}")
    graph.invoke(Command(resume={"approved": False, "reason": "Ditolak otomatis oleh smoke test."}), cfg)
    return CheckResult("sampai_persetujuan_admin", True)


def _check_citation(bound, history: list, call: dict) -> CheckResult:
    """Beri model hasil search_kb yang tetap (isi SOP VPN), lalu cek sitasi di jawaban akhirnya."""
    chunks = [c for c in load_chunks() if c.source == VPN_SOP]
    answer = bound.invoke([*history, ToolMessage(format_context(chunks), tool_call_id=call["id"])]).content or ""
    valid = {c.citation for c in chunks}
    cited = set(re.findall(r"\[([^\[\]]+\.md#[^\[\]]+)\]", answer))
    if cited & valid:
        return CheckResult("jawaban_bersitasi", True, f"sitasi: {sorted(cited & valid)}")
    return CheckResult("jawaban_bersitasi", False, f"tidak ada sitasi yang valid {sorted(valid)}. Jawaban: {answer[:200]!r}")


def _check_args(call: dict) -> CheckResult:
    try:
        parsed = search_kb.args_schema.model_validate(call["args"])
    except ValidationError as e:
        return CheckResult("argumen_valid", False, f"argumen {call['args']!r} tidak sesuai skema: {e.errors()[0]['msg']}")
    if not parsed.query.strip():
        return CheckResult("argumen_valid", False, "query kosong")
    return CheckResult("argumen_valid", True, f"query={parsed.query!r}")


def main() -> int:
    from agent.graph import default_llm
    from monitoring.tracing import flush

    print(f"Model: {config.MODEL_NAME} di {config.VLLM_BASE_URL}")
    results = run_checks(default_llm(), workdir=config.DATA_DIR)
    flush()
    for r in results:
        print(f"{'LULUS' if r.passed else 'GAGAL':5}  {r.name}  {r.detail}")
    passed = all(r.passed for r in results)
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = config.RESULTS_DIR / "tool_calling_check.json"
    out.write_text(json.dumps({"model": config.MODEL_NAME, "base_url": config.VLLM_BASE_URL, "passed": passed,
                               "checks": [asdict(r) for r in results]}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nHASIL: {'LULUS' if passed else 'GAGAL'}  (detail di {out})")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
