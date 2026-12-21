# Private evaluation boundary

Keep the pack, all transcripts, credentials and row-level results outside Git. Only publish aggregates. The script uses isolated tenants in a disposable test database, a local HTTPX transport and the deterministic agent. No TMS or LLM credentials are needed. PostgreSQL will contain encrypted records and synthetic identifiers. Discard the test database after analysis.

Use [the test setup](../README.md#disposable-integration-tests) and set RELAY_SAMPLE_FILE to the absolute external sample_conversations.jsonl path. In PowerShell from the repository root run

```powershell
$env:PYTHONPATH="$PWD\backend;$PWD\backend\tests"
uv run --locked python evaluation/replay.py $env:RELAY_SAMPLE_FILE --development
uv run --locked python evaluation/replay.py $env:RELAY_SAMPLE_FILE
```

On Linux use `PYTHONPATH=backend:backend/tests` and `"$RELAY_SAMPLE_FILE"`. The optional --limit argument selects a smoke subset. The development flag excludes held-out scripts. Review [the scoring protocol](../docs/agent-implementation-validation.md#private-replay) before interpreting results.
