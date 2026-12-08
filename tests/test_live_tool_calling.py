"""Tes live: memanggil model sungguhan sesuai ENV_FILE. Jalankan dengan: ENV_FILE=.env.local-ollama pytest -m live"""
import pytest

from agent.graph import default_llm
from evals.tool_calling_check import run_checks


@pytest.mark.live
def test_configured_model_passes_every_tool_calling_check(isolated_data):
    results = run_checks(default_llm(), workdir=isolated_data)

    failed = [f"{r.name}: {r.detail}" for r in results if not r.passed]
    assert not failed, "\n".join(failed)
