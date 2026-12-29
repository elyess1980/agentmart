# AgentMart

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.116-009688?logo=fastapi&logoColor=white)
![Tests](https://img.shields.io/badge/tests-passing-brightgreen)
![License](https://img.shields.io/badge/License-MIT-green.svg)

A local prototype that sells cited answers to AI agents using simulated micro-payments. An agent asks a question, the system searches a local document corpus, returns an answer with its sources, verifies it with an LLM, and charges a small simulated fee only when appropriate. No real money or blockchain is used.

## What it does

    question
    -> API-key authentication
    -> balance and daily-cap check
    -> BM25 retrieval over a local corpus
    -> extractive answer with citations
    -> optional LLM verification via Groq
    -> charge only after an acceptable answer
    -> payment receipt and audit log
    -> JSON response

A buyer is never charged when no answer is found. Sending the same request twice with the same idempotency key produces only one charge.

When LLM verification is enabled, an answer that fails verification is not charged.

## Measured quality

Measured on a golden dataset of 30 questions over 10 documents.

Metric	Value
Retrieval Recall@3	0.90
Retrieval Recall@5	0.93
Answer hit rate	0.83 (25/30)
Wrong answers among billed, verifier off	17%
Wrong answers among billed, verifier on	8%
Average answer length	436 characters
Tests passing	82

Retrieval is lexical and uses BM25. A score-based ResearchAgent trigger was investigated and rejected: good and bad answer scores overlap too much on the current corpus. The measured decision is documented in docs/architecture.md.

## Tech stack

• Python 3.12, managed with uv
• FastAPI for the HTTP API
• SQLAlchemy and SQLite for persistent local storage
• BM25 for lexical document retrieval
• pypdf for PDF text extraction
• httpx for the Groq client
• pytest for automated testing

## Project layout

    api/          FastAPI application, routes, schemas and middleware
    core/         configuration, security, money helpers and database models
    payments/     simulated wallet, daily cap and idempotent charging
    rag/          ingestion, BM25 retrieval and extractive answer generation
    llm/          Groq client, daily quota and answer verifier
    tools/        read-only corpus search tool
    governance/   audit logging
    evals/        golden dataset and quality measurements
    scripts/      setup, demonstration and inspection commands
    tests/        unit and integration tests
    docs/         architecture and operational documentation
    corpus/       sample Markdown and PDF documents

## One-command installation on Windows

Requirements:

• Windows PowerShell
• uv
• Python 3.12

After cloning the repository, run:

    .\scripts\setup.ps1

The script:

1. Checks that uv and Python 3.12 are available.
2. Installs the project dependencies.
3. Creates .env from .env.example when needed.
4. Initialises the SQLite database.
5. Creates the test buyer and may print an API key.
6. Runs the complete test suite.

Copy a newly generated API key immediately and keep it private. Raw API keys are never stored and cannot be recovered later.

uv installation instructions are available at:

https://docs.astral.sh/uv/getting-started/installation/

## Manual installation

    uv sync
    uv run python -m scripts.init_db

## Run the API

    uv run python -m api

Then open:

• Health check: http://127.0.0.1:8000/healthz
• Interactive API documentation: http://127.0.0.1:8000/docs

Stop the server with Ctrl + C.

## Run with Docker

You can run AgentMart without installing Python or `uv` locally.

Using Docker Compose (recommended):

    docker compose up --build -d

Then open:

• Health check: http://127.0.0.1:8000/healthz
• Interactive API documentation: http://127.0.0.1:8000/docs

The SQLite database is persisted in a named Docker volume (`agentmart_db`) mounted at `/app/database`. To initialise the database and create a test buyer:

    docker compose exec api python -m scripts.init_db

Stop the container with:

    docker compose down

Or build and run with plain Docker:

    docker build -t agentmart .
    docker run --rm -p 8000:8000 agentmart

An optional `.env` file is picked up automatically by `docker-compose.yml` if present.

## Run the demonstration

Run the complete flow against a temporary in-memory database:

    uv run python -m scripts.demo

The demonstration shows:

• the initial wallet balance;
• one paid answer with citations;
• an idempotent replay that is not charged again;
• an off-topic question that is not charged;
• a request without an API key that is refused;
• the final transaction and audit state.

The demonstration does not modify the main local database.

## Ask a question

Replace THE_KEY with the API key printed during database initialisation:

    $headers = @{ "X-API-Key" = "THE_KEY" }
    $body = @{
        question = "What measures help mitigate supply chain disruption?"
        idempotency_key = "example-001"
    } | ConvertTo-Json

    Invoke-RestMethod `
        -Method Post `
        -Uri http://127.0.0.1:8000/answer `
        -Headers $headers `
        -ContentType "application/json" `
        -Body $body |
        ConvertTo-Json -Depth 6

A successful response includes:

• the answer;
• citations and chunk identifiers;
• the verification state;
• the price;
• the payment receipt;
• the wallet balance after payment.

## Check the wallet

    Invoke-RestMethod `
        -Method Get `
        -Uri http://127.0.0.1:8000/wallet `
        -Headers $headers |
        ConvertTo-Json -Depth 4

The response includes the balance, spending for the current UTC day, remaining daily allowance and answer price.

## Enable Groq verification

LLM verification is optional. AgentMart works without it.

To enable it:

1. Create an API key at https://console.groq.com.
2. Open the local .env file.
3. Set the following values:

        LLM_PROVIDER=groq
        LLM_MODEL=openai/gpt-oss-120b
        LLM_FALLBACK_MODEL=openai/gpt-oss-20b
        LLM_API_KEY=your_private_key_here
        LLM_DAILY_CALL_LIMIT=100
        LLM_VERIFY_ANSWERS=true
        LLM_VERIFY_FAIL_CLOSED=false

4. Restart the API.

Never place the real key in .env.example, source code, Git, screenshots or chat messages.

## Verification states

The verified field has three possible values:

Value	Meaning	Charged?
true	Groq checked the answer and accepted it	Yes
false	The answer failed verification	No
null	No LLM verification happened	Depends on the configured mode

The default is fail-open. If Groq is unavailable, the extractive answer may still be charged, but verified remains null.

For strict behaviour, set:

    LLM_VERIFY_FAIL_CLOSED=true

In strict mode, an unavailable verifier blocks the answer and nothing is charged.

## Groq quota

AgentMart maintains a persistent local quota in SQLite:

    LLM_DAILY_CALL_LIMIT=100

One reservation is made before every Groq network attempt. A fallback attempt consumes another reservation. The counter is grouped by UTC date and resets automatically on the next UTC day.

To inspect today’s counter:

    uv run python -c "from datetime import datetime, timezone; from core.db.models import LlmDailyUsage; from core.db.session import SessionLocal; s=SessionLocal(); day=datetime.now(timezone.utc).date().isoformat(); row=s.get(LlmDailyUsage, day); print('calls today:', 0 if row is None else row.call_count); s.close()"

## Run the tests

    uv run pytest -q

The automated tests do not contact the real Groq API and do not consume the daily quota.

## Run the quality reports

    uv run python -m evals.suites.retrieval_metrics
    uv run python -m evals.suites.answer_metrics
    uv run python -m evals.suites.diagnose_answers

The verifier evaluation makes real Groq calls:

    uv run python -m evals.suites.verification_metrics

It consumes approximately 30 Groq requests and should only be run intentionally.

## Security properties

• Identity comes only from the API key, never from the request body.
• Only a SHA-256 hash of each API key is stored.
• A buyer can read only their own wallet.
• Document text is treated as data, never as executable instructions.
• The answer price comes from configuration, never from corpus content.
• Money is stored as integer micro-USDC.
• A buyer is not charged when no answer is found.
• Idempotency keys prevent duplicate charges.
• Concurrent debits use a conditional SQL update to prevent lost updates.
• Refusals and payment events are audited.
• Secrets remain in .env, which Git ignores.
• verified: true is returned only when the LLM was actually consulted.

## Current limitations

• Payments are simulated. No real USDC or blockchain is used.
• The API runs locally and is not publicly deployed.
• The corpus contains sample documents for testing.
• Retrieval is lexical; no embeddings or vector database are active.
• Scanned PDFs without a text layer are rejected because OCR is not included.
• SQLite is suitable for this local version, not for large production traffic.
• A multi-agent runtime is intentionally not included.
• The rate limiter is in memory and resets when the process restarts.

## Démo en ligne

Une instance publique est disponible sur Render :

🔗 https://agentmart.onrender.com

Endpoints :
• `GET /healthz` — santé de l'API
• `POST /answer` — poser une question (nécessite `X-API-Key`)
• `GET /wallet` — consulter le solde

## Roadmap

• Déploiement public avec HTTPS
• Embeddings + recherche vectorielle (Qdrant/Pinecone)
• Paiements réels (Stripe/Lightning) optionnels
• Multi-agent runtime avec supervision
• Rate limiter persistant (Redis)

## Troubleshooting

Operational procedures belong in docs/runbook.md, including:

• lost or compromised API keys;
• Groq downtime and quota exhaustion;
• database recovery;
• wallet top-ups;
• test failures;
• rate-limit errors;
• rollback to a stable Git tag.

## Status

AgentMart version 1.0 is a complete local prototype with:

• cited RAG answers;
• Markdown, text and PDF ingestion;
• simulated micro-payments;
• persistent wallets, transactions and audit records;
• API-key authentication;
• idempotency and concurrency protection;
• optional Groq verification;
• a persistent daily LLM quota;
• measured retrieval and answer quality;
• an end-to-end demonstration;
• one-command Windows installation;
• 82 passing tests.

A score-based ResearchAgent trigger was tested and rejected based on measurements. The read-only search tool remains available for a future agent when a reliable trigger or a larger corpus justifies it.


