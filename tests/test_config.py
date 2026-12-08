import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _model_name_with(env_extra: dict) -> str:
    env = {k: v for k, v in os.environ.items() if k not in {"MODEL_NAME", "ENV_FILE"}}
    env.update(env_extra)
    out = subprocess.run(
        [sys.executable, "-c", "import config; print(config.MODEL_NAME)"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=True,
    )
    return out.stdout.strip()


def test_env_file_selects_which_dotenv_file_is_loaded(tmp_path):
    local = tmp_path / ".env.local-test"
    local.write_text("MODEL_NAME=model-dari-env-file\n", encoding="utf-8")

    assert _model_name_with({"ENV_FILE": str(local)}) == "model-dari-env-file"


def test_real_environment_variables_win_over_the_env_file(tmp_path):
    local = tmp_path / ".env.local-test"
    local.write_text("MODEL_NAME=model-dari-env-file\n", encoding="utf-8")

    assert _model_name_with({"ENV_FILE": str(local), "MODEL_NAME": "model-dari-shell"}) == "model-dari-shell"


def test_llm_extra_body_is_sent_with_every_model_request(monkeypatch):
    import config
    from agent.graph import default_llm

    monkeypatch.setattr(config, "LLM_EXTRA_BODY", {"chat_template_kwargs": {"enable_thinking": False}})

    assert default_llm().extra_body == {"chat_template_kwargs": {"enable_thinking": False}}


def test_llm_extra_body_is_read_as_json_from_the_env_file(tmp_path):
    local = tmp_path / ".env.local-test"
    local.write_text('LLM_EXTRA_BODY={"chat_template_kwargs": {"enable_thinking": false}}\n', encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in {"LLM_EXTRA_BODY", "ENV_FILE"}}
    env["ENV_FILE"] = str(local)

    out = subprocess.run([sys.executable, "-c", "import config; print(config.LLM_EXTRA_BODY)"],
                         cwd=ROOT, env=env, capture_output=True, text=True, check=True)

    assert out.stdout.strip() == "{'chat_template_kwargs': {'enable_thinking': False}}"
