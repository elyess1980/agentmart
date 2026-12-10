# AgentMart

AgentMart is a local prototype that sells cited answers to AI agents using
simulated micro-payments. An agent asks a question, the system finds the
answer in a local document corpus, returns it with its sources, and charges
a small simulated fee. No real money and no blockchain are used.

## What it does

    question
    -> API-key authentication (one key per buyer)
    -> balance and daily-cap check
    -> BM25 retrieval over a local corpus
    -> extractive cited answer
    -> charge only if an answer was found
    -> payment receipt + audit log
    -> JSON response

A buyer is never charged when no answer is found. The same request sent twice
(same idempotency key) is charged only once.

## Measured quality

Measured on a golden dataset of 30 questions over 10 documents.

| Metric | Value |
|--------|-------|
| Retrieval Recall@3 | 0.90 |
| Answer hit rate | 0.83 (25/30) |
| Average answer length | 436 characters |
| Tests passing | 57 |

Retrieval is lexical (BM25). Local semantic embeddings are planned only when
the corpus grows to about 50 documents or Recall@3 drops below 0.85.

## Tech stack

- Python 3.12, managed with uv
- FastAPI for the HTTP API
- SQLAlchemy and SQLite for storage
- pypdf for reading PDF documents
- pytest for the test suite

## Project layout

    api/          FastAPI app: /healthz, /answer, /wallet, middlewares
    core/         config, security, money helpers, database models
    payments/     simulated wallet: charge, credit, daily cap, idempotency
    rag/          ingestion, BM25 retriever, extractive cited answerer
    governance/   audit log for refusals
    evals/        golden dataset and quality metrics
    scripts/      setup and inspection scripts
    tests/        unit and integration tests
    docs/         architecture and runbook
    corpus/       sample documents (Markdown and PDF)

## Setup

Requires Python 3.12 and uv.

    uv sync
    uv run python -m scripts.init_db

init_db creates the local database and a test buyer, and prints one test
API key. Keep that key private.

## Run the API

    uv run python -m api

Then open http://127.0.0.1:8000/healthz and http://127.0.0.1:8000/docs.
Stop the server with Ctrl + C.

## Ask a question

Replace THE_KEY with the key printed by init_db.

    $headers = @{ "X-API-Key" = "THE_KEY" }
    $body = @{ question = "What measures help mitigate supply chain disruption?" } | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/answer -Headers $headers -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 6

## Run the demo

This command runs the full flow against a temporary in-memory database:

    uv run python -m scripts.demo

It shows: initial wallet balance, one paid cited answer, one replay that does
not charge again, one off-topic question that is not charged, one rejected
request without an API key, and the final ledger state.

## Run the tests and the quality report

    uv run pytest -q
    uv run python -m evals.suites.retrieval_metrics
    uv run python -m evals.suites.answer_metrics

## Security notes

- Identity comes only from the API key, never from the request body.
- A buyer can only read their own wallet.
- Document text is treated as data, never as instructions.
- Only a hash of each API key is stored, never the raw key.
- Secrets live only in .env, which is never committed.
- Money is stored as integer micro-USDC to avoid rounding errors.

## Status

Version 1 is complete: retrieval, cited answers, simulated payments, API,
rate limiting and audit logging, all covered by 57 tests. A multi-agent
runtime is intentionally not built yet.

