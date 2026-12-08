from langchain_core.messages import AIMessage

from evals.tool_calling_check import run_checks
from tests.fakes import scripted, tool_call


def _by_name(results):
    return {r.name: r for r in results}


def test_model_that_calls_search_kb_passes_the_first_check(tmp_path):
    llm = scripted(
        tool_call("search_kb", {"query": "VPN macet di 98%"}),
        AIMessage("Jalankan ipconfig /flushdns lalu sambungkan ulang [it-003-vpn.md#Macet di 98%]."),
    )

    results = _by_name(run_checks(llm, workdir=tmp_path, include_approval=False))

    assert results["memanggil_search_kb"].passed


def test_model_that_answers_in_plain_text_fails_the_first_check(tmp_path):
    llm = scripted(AIMessage("Coba restart laptop Anda."))

    results = _by_name(run_checks(llm, workdir=tmp_path, include_approval=False))

    assert not results["memanggil_search_kb"].passed


def test_search_kb_call_with_missing_query_fails_the_argument_check(tmp_path):
    llm = scripted(tool_call("search_kb", {"q": "vpn"}), AIMessage("Tidak tahu."))

    results = _by_name(run_checks(llm, workdir=tmp_path, include_approval=False))

    assert results["memanggil_search_kb"].passed
    assert not results["argumen_valid"].passed


def test_search_kb_call_with_a_query_passes_the_argument_check(tmp_path):
    llm = scripted(tool_call("search_kb", {"query": "VPN macet"}), AIMessage("Tidak tahu."))

    results = _by_name(run_checks(llm, workdir=tmp_path, include_approval=False))

    assert results["argumen_valid"].passed


def test_answer_citing_the_vpn_sop_section_passes_the_citation_check(tmp_path):
    llm = scripted(
        tool_call("search_kb", {"query": "VPN macet di 98%"}),
        AIMessage("Jalankan ipconfig /flushdns lalu sambungkan ulang [it-003-vpn.md#Gejala dan solusi]."),
    )

    results = _by_name(run_checks(llm, workdir=tmp_path, include_approval=False))

    assert results["jawaban_bersitasi"].passed


def test_answer_without_a_citation_fails_the_citation_check(tmp_path):
    llm = scripted(
        tool_call("search_kb", {"query": "VPN macet di 98%"}),
        AIMessage("Jalankan ipconfig /flushdns lalu sambungkan ulang."),
    )

    results = _by_name(run_checks(llm, workdir=tmp_path, include_approval=False))

    assert not results["jawaban_bersitasi"].passed


def test_citation_to_a_section_that_does_not_exist_fails_the_citation_check(tmp_path):
    llm = scripted(
        tool_call("search_kb", {"query": "VPN macet di 98%"}),
        AIMessage("Jalankan ipconfig /flushdns [it-003-vpn.md#Bagian karangan]."),
    )

    results = _by_name(run_checks(llm, workdir=tmp_path, include_approval=False))

    assert not results["jawaban_bersitasi"].passed


def _passing_rag_turns():
    return (
        tool_call("search_kb", {"query": "VPN macet di 98%"}),
        AIMessage("Jalankan ipconfig /flushdns [it-003-vpn.md#Gejala dan solusi]."),
    )


def test_model_that_calls_reset_password_reaches_admin_approval(isolated_data):
    llm = scripted(
        *_passing_rag_turns(),
        tool_call("reset_password", {"ticket_id": "TKT-0001"}),
        AIMessage("Permintaan reset ditolak admin."),
    )

    results = _by_name(run_checks(llm, workdir=isolated_data))

    assert results["sampai_persetujuan_admin"].passed


def test_model_that_never_calls_reset_password_fails_the_approval_check(isolated_data):
    llm = scripted(*_passing_rag_turns(), AIMessage("Silakan datang ke meja IT."))

    results = _by_name(run_checks(llm, workdir=isolated_data))

    assert not results["sampai_persetujuan_admin"].passed
