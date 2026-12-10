# AgentMart Runbook

Short answers to real problems. Every command is copy-paste ready from the
project root.

## Start and stop

Start the API:

    uv run python -m api

Stop: press Ctrl + C in the same window.

Health check: open http://127.0.0.1:8000/healthz. The response must include
"chunks_loaded" greater than zero and "retriever_ready": true.

## I lost my API key

Keys are stored as a SHA-256 hash, so the raw key cannot be recovered.
Create a new buyer and a new key:

    uv run python -m scripts.init_db

If the buyer already exists, init_db does not print a new key. To force a
new key for the existing test buyer:

    uv run python -m scripts.rotate_test_key

The old key is deactivated. Future requests with it return 401.

## A key appeared somewhere it should not

Treat it as compromised, even in a screenshot. Rotate it immediately with
the command above. Then search the git history and your terminal scrollback
for the leaked value and the file where it appeared. Remove the file from
the terminal buffer and clear the screen.

## Groq is down or the daily quota is reached

By default, the project is fail-open: an unreachable LLM does not block the
buyer, and the response returns verified: null with a normal charge. The
full behaviour is in docs/architecture.md under "Answer verification
states".

To refuse billing when the LLM is unavailable, set in .env:

    LLM_VERIFY_FAIL_CLOSED=true

To see today's local Groq counter:

    uv run python -c "from datetime import datetime, timezone; from core.db.models import LlmDailyUsage; from core.db.session import SessionLocal; s=SessionLocal(); day=datetime.now(timezone.utc).date().isoformat(); row=s.get(LlmDailyUsage, day); print('calls today:', 0 if row is None else row.call_count); s.close()"

The counter resets automatically at midnight UTC.

To disable LLM verification entirely:

    # in .env
    LLM_VERIFY_ANSWERS=false

Restart the API. The /answer endpoint keeps working, now in the v1 mode
(no LLM call, verified: null).

## The daily spend cap blocks a buyer

Daily spend cap is DAILY_SPEND_CAP_USDC=1.00 in .env and applies per
buyer, per UTC day. Charges that would exceed it return HTTP 402. The cap
resets at midnight UTC. To raise it, change the value in .env and
restart the API.

## A buyer has no funds

The simulated wallet starts at DEFAULT_BUYER_BALANCE_USDC. To top up an
existing buyer manually inside Python:

    uv run python -c "from core.db.session import SessionLocal; from payments import wallet as w; s=SessionLocal(); print('new balance:', w.credit(s, buyer_id=1, amount_usdc=10.0, reason='manual topup')); s.close()"

The credit is written to the transaction log and the audit log.

## The database is corrupted or lost

The database file is database/agentmart.sqlite. It is not tracked in Git.
If it is missing or broken, re-initialise:

    Remove-Item database\agentmart.sqlite -ErrorAction SilentlyContinue
    uv run python -m scripts.init_db

This creates a fresh database and prints a new API key. Simulated balances
and past transactions are not restored. For a real deployment, back up this
file regularly.

## A test fails

Full run with details:

    uv run pytest -v

Run only the failing test:

    uv run pytest tests\integration\test_answer_verification.py::test_verified_answer_is_charged -v

Tests never call the real Groq API. A failing test that mentions the
network is almost always a stale .env or a modified source file. Check:

    git status
    git diff

## Rate limit returns 429

The rate limit is RATE_LIMIT_PER_MINUTE=30 per API key, in memory, reset
on restart. If a buyer hits 429 during legitimate testing, wait one minute
or raise the value in .env and restart.

## Roll back to a known good version

Tag v0.9.0 marks the state before the search tool was added. To inspect:

    git log v0.9.0 -1

To temporarily switch to it for debugging:

    git checkout v0.9.0
    uv run pytest -q

To return to the latest version:

    git checkout main

To permanently revert the current branch to v0.9.0 (destructive, only on a
scratch clone):

    git reset --hard v0.9.0

## Where things live

â€¢ Source: api/, core/, payments/, rag/, llm/, tools/
â€¢ Documents sold: corpus/
â€¢ Golden dataset: evals/datasets/golden_dataset.json
â€¢ Database: database/agentmart.sqlite
â€¢ Secrets: .env (never commit; .env.example is safe)
â€¢ Quality reports: uv run python -m evals.suites.<name>


