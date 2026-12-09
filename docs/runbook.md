# AgentMart Runbook (v1)

## Start the API

    uv run python -m api

Then open http://127.0.0.1:8000/healthz and http://127.0.0.1:8000/docs
Stop the server with Ctrl + C.

## Create or reset the local database

    uv run python -m scripts.init_db

Rotate the test buyer API key (prints a new key once):

    uv run python -m scripts.rotate_test_key

## Run all checks

    uv run pytest -q
    uv run python -m evals.suites.retrieval_metrics
    uv run python -m evals.suites.answer_metrics

## Inspect the database

    uv run python -c "from core.db.session import SessionLocal; from core.db.models import Wallet, Transaction, AuditLog; s=SessionLocal(); print('balance:', s.query(Wallet).one().balance_usdc); print('transactions:', s.query(Transaction).count()); print('audit rows:', s.query(AuditLog).count()); s.close()"

## Rollback

    uv run python -m scripts.rollback

Follow the printed commands. The script never changes anything by itself.

## Incident checklist

1. Stop the server (Ctrl + C).
2. Run: uv run python -m scripts.rollback
3. If a recent change broke the app, reset to the last green commit.
4. Re-run: uv run pytest -q  (must be all green before restarting).
5. Restart: uv run python -m api
