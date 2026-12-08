import config
from monitoring import tracing


def test_run_config_tags_traces_with_the_run_environment(monkeypatch):
    monkeypatch.setattr(config, "RUN_ENV", "local")

    cfg = tracing.run_config("U003", "thread-1", tags=["eval"])

    assert cfg["metadata"]["langfuse_tags"] == ["eval", "local"]
    assert cfg["configurable"] == {"thread_id": "thread-1", "user_id": "U003"}
