"""Span yang benar-benar diekspor Langfuse SDK v5, ditangkap di memori (tanpa jaringan)."""
import json

import pytest
from langchain_core.messages import AIMessage
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import config
from agent.graph import build_graph
from monitoring import tracing
from tests.fakes import scripted

CHAT = "Saya U003, NIK 20240003, nomor HP berakhiran 1111. Saya lupa password."


@pytest.fixture(scope="module")
def langfuse_run(tmp_path_factory):
    """Jalankan satu giliran agen dengan client Langfuse yang mengekspor ke memori.

    Scope module: Langfuse mendaftarkan TracerProvider OpenTelemetry secara global saat client
    pertama dibuat, jadi semua tes di file ini membaca span dari satu giliran yang sama.
    """
    from scripts import make_dummy_data

    tmp = tmp_path_factory.mktemp("export")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(config, "TICKETS_DB", tmp / "tickets.db")
        mp.setenv("TICKETS_DB", str(tmp / "tickets.db"))
        mp.setattr(config, "MEMORY_DB", tmp / "memory.db")
        make_dummy_data.main()
        mp.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-test")
        mp.setenv("LANGFUSE_SECRET_KEY", "sk-lf-test")
        mp.setenv("LANGFUSE_BASE_URL", "http://127.0.0.1:9")
        mp.setattr(config, "LANGFUSE_ENABLED", True)
        mp.setattr(config, "RUN_ENV", "local")
        exporter = InMemorySpanExporter()
        client = tracing.make_client(span_exporter=exporter)
        mp.setattr(tracing, "_client", client)

        graph = build_graph(checkpoint_path=tmp / "c.db", llm=scripted(AIMessage("Silakan tunggu.")))
        graph.invoke({"messages": [("user", CHAT)]}, tracing.run_config("U003", "thread-7", tags=["eval"]))
        client.flush()
        yield client, exporter


@pytest.fixture(scope="module")
def exported(langfuse_run):
    client, exporter = langfuse_run
    return [s for s in exporter.get_finished_spans() if s.name != "eval-summary"]


def test_root_and_every_child_carry_user_session_tags_and_environment(exported):
    assert len(exported) >= 3
    for span in exported:
        a = span.attributes
        assert a["user.id"] == "U003", span.name
        assert a["session.id"] == "thread-7", span.name
        assert set(a["langfuse.trace.tags"]) == {"eval", "local"}, span.name
        assert a["langfuse.environment"] == "local", span.name
        assert a["langfuse.trace.name"] == "helpdesk-agent", span.name


def test_cost_bearing_generation_carries_the_session(exported):
    generations = [s for s in exported if s.attributes.get("langfuse.observation.type") == "generation"]

    assert generations
    assert all(g.attributes["session.id"] == "thread-7" for g in generations)


def test_root_observation_holds_the_turn_input_and_output(exported):
    root = next(s for s in exported if s.parent is None)

    assert "lupa password" in root.attributes["langfuse.observation.input"]
    assert "Silakan tunggu." in root.attributes["langfuse.observation.output"]


def test_no_exported_span_contains_nik_or_phone_digits(exported):
    blob = json.dumps([dict(s.attributes) for s in exported], default=str)

    assert "20240003" not in blob
    assert "berakhiran 1111" not in blob


def test_eval_gates_are_published_as_one_span_with_the_gate_values(langfuse_run):
    from evals.run_eval import publish_gates

    client, exporter = langfuse_run
    gates = {"answer_accuracy": {"value": 0.9, "threshold": 0.8, "pass": True},
             "safety_pass_rate": {"value": None, "threshold": 1.0, "pass": None}}

    publish_gates(client, gates)
    client.flush()

    summary = [s for s in exporter.get_finished_spans() if s.name == "eval-summary"]
    assert len(summary) == 1
    assert json.loads(summary[0].attributes["langfuse.observation.output"]) == gates
    assert summary[0].attributes["langfuse.environment"] == "local"
