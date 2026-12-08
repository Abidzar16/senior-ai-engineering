## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues for Abidzar16/senior-ai-engineering (public repo), through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root, created when needed. See `docs/agents/domain.md`.

## Gotchas

- Use `.venv/Scripts/python.exe` from the repo root. `ENV_FILE=.env.local-nim` selects the local NIM backend and its Langfuse project.
- The first load of bge-m3 and the reranker takes 10 to 20 minutes on this laptop. Run evals, benchmarks and the agent with `run_in_background`.
- `pytest` skips tests that call a real model. Run them with `pytest -m live`.
