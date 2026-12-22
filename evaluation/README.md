# Private evaluation boundary

## Hardening runs

Use the same locked test environment described below. Run from the repository root with RELAY_ENV=test, a private DATABASE_URL for a disposable migrated PostgreSQL database ending in _test, and PYTHONPATH including backend and backend/tests. The offline scripts require no hosted credentials.

```powershell
uv run --locked python evaluation/challenge.py
uv run --locked python evaluation/challenge.py --transfer
uv run --locked python evaluation/replay.py $env:RELAY_SAMPLE_FILE
uv run --locked python evaluation/load_check.py
```

Set RELAY_NDR_FILE to the external pilot NDR file for the last command. Use a separate empty database for load testing and discard it afterward. The browser script uses the [synthetic demo setup](../docs/frontend-implementation-validation.md#local-demonstration). Default ports are 5173 and 8000. Optional RELAY_QA=1 selects 5174 and 8001 for the browser runner and test API. Configure WEB_ORIGIN and the test proxy accordingly. Use fresh demo fixtures per run.

The opt-in command `uv run --locked python evaluation/sandbox_check.py --create-disposable-fixtures` performs real sandbox writes. Use it only with authorization for disposable fixtures. It creates two tenants, exercises the in-process evaluator across a restart and compares an independent same-key replay against the hosted timeline. It prints aggregate evidence only. A remote 5xx may interrupt the check. Never blindly resubmit a possibly committed mutation. Use a fresh run and inspect the recorded stage.

Keep the pack, all transcripts, credentials and row-level results outside Git. Only publish aggregates. The script uses isolated tenants in a disposable test database, a local HTTPX transport and the deterministic agent. No TMS or LLM credentials are needed. PostgreSQL will contain encrypted records and synthetic identifiers. Discard the test database after analysis.

Use [the test setup](../README.md#disposable-integration-tests) and set RELAY_SAMPLE_FILE to the absolute external sample_conversations.jsonl path. In PowerShell from the repository root run

```powershell
$env:PYTHONPATH="$PWD\backend;$PWD\backend\tests"
uv run --locked python evaluation/replay.py $env:RELAY_SAMPLE_FILE --development
uv run --locked python evaluation/replay.py $env:RELAY_SAMPLE_FILE
```

On Linux use `PYTHONPATH=backend:backend/tests` and `"$RELAY_SAMPLE_FILE"`. The optional --limit argument selects a smoke subset. The development flag excludes held-out scripts. Review [the scoring protocol](../docs/agent-implementation-validation.md#private-replay) before interpreting results.
