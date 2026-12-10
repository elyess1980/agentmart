AgentMart Architecture (v1)

AgentMart is a local prototype that sells cited answers to AI agents using
simulated micro-payments. No real money and no blockchain are used in v1.

Flow

question
-> API-key authentication (one key per buyer)
-> balance and daily-cap check (no charge yet)
-> BM25 retrieval over a local corpus
-> extractive cited answer
-> charge only if an answer was found
-> payment receipt + audit log
-> JSON response

Components

• core/config.py        : validated settings loaded from .env
• core/security.py      : SHA-256 hashing of API keys (raw keys never stored)
• core/money.py         : USDC <-> integer micro-USDC conversion
• core/db/              : SQLAlchemy models and session (buyers, api_keys,
                          wallets, transactions, audit_log)
• payments/wallet.py    : simulated charge/credit, daily cap, idempotency,
                          all arithmetic in integer micro-USDC
• rag/ingestion_pipeline.py : read + normalize + chunk documents
• rag/retriever.py      : deterministic BM25 retriever with stopwords
• rag/answerer.py       : extractive, cited, deterministic answer builder
• api/                  : FastAPI app, /healthz, /answer, /wallet,
                          middlewares, deps
• governance/audit.py   : records refusals without storing secrets
• evals/                : golden dataset, retrieval and answer metrics

Security properties (by design)

• Identity comes only from the API key, never from the request body.
• A buyer can only read their own wallet (GET /wallet).
• Document text is treated as DATA, never as instructions.
• The answer price comes from configuration, never from document content.
• A buyer is never charged when no answer is found.
• Idempotency keys are scoped to the buyer and bound to the question.
• Refusals (401, 403, 402, 409) are written to the audit log.
• Per-API-key rate limiting returns 429 beyond the configured limit.
• Money is stored as integer micro-USDC (1 USDC = 1_000_000 micro).
• Secrets live only in .env, which is never committed.

Verified (tests passing, 77 tests)

• Money: USDC <-> micro conversion, exact storage of 0.05, round trips.
• Wallet: debit, daily cap, idempotency, inactive buyer, unknown buyer.
• Ingestion: normalization, chunking, overlap rules, file types.
• Retrieval: ranking, top_k, unrelated query returns nothing.
• Answer: cited snippets, price from argument, weak results dropped,
  empty question rejected.
• API /answer: auth 401, paid answer charges once, replay does not recharge,
  no-answer does not charge, empty question 422, idempotency conflict 409.
• API /wallet: requires a key, shows balance, reflects a paid answer,
  reading never charges.
• Middlewares: X-Request-ID present, rate limit returns 429, refusals audited.
• Concurrency: same key -> one debit; different keys -> two debits (conditional SQL UPDATE prevents any lost update).
• Manual runs confirmed: balance 10.00 -> 9.95 after one paid answer,
  GET /wallet returns 200 with a key and 401 without.

NOT verified / known limits

• Retrieval is lexical only. Measured on 30 questions over 10 documents:
  Recall@3 = 0.90, Answer hit rate = 0.83. With LLM verifier: wrong share among billed answers drops from 17% to 8% (30-question sample).
  5 misses: 2 retrieval (e.g. "harbours" vs "ports"), 2 filtered, 1 sentence.
• USDC floats still exist at the API edges (input config, JSON output);
  all storage and arithmetic use integers.
• Concurrency with different keys is now safe (conditional SQL UPDATE).
• Rate limit is in-memory and per-process; it resets on restart.
• No multi-agent runtime. agents/ and orchestration/ are intentionally absent.

Triggers for v2

• Corpus reaches about 50 documents, OR Recall@3 < 0.85 on a larger set
  -> add local semantic embeddings (hybrid BM25 + vectors).
• A second deterministic step beyond "answer" is needed
  -> introduce the agent loop (agents/, orchestration/, tools/).
• Real payments considered
  -> make the balance update atomic in SQL, test concurrent charges with
     different keys, add testnet, red-team first.







## Answer verification states

The `verified` field in /answer has three values and never lies:

- `true`  : the LLM checked the answer against its citations and passed it.
- `false` : the LLM checked it and refused it, OR the LLM was unavailable
            while LLM_VERIFY_FAIL_CLOSED=true. Nothing is charged.
- `null`  : no verification happened (LLM_VERIFY_ANSWERS=false, the LLM was
            unavailable in fail-open mode, or the request was a replay).
            The answer is charged exactly as in v1.

Default is fail-open: an unreachable LLM must not block a paying buyer.
Set LLM_VERIFY_FAIL_CLOSED=true to refuse billing instead.

## ResearchAgent: investigated, not built

An internal agent was planned to fix the 5 known answer failures (2
retrieval, 2 filtered, 1 sentence) by rewriting weak queries with an LLM.

Before writing any agent code, the trigger was measured for free: would a
low BM25 score reliably flag the failing questions? Measured on the
30-question golden set:

- good answers scored between 4.11 and 15.74
- bad answers scored between 1.93 and 8.89

The two ranges overlap completely. No score threshold separates good
answers from bad ones on this corpus, so a score-based trigger would wake
the agent on good questions (wasting quota) and stay asleep on several bad
ones (no gain). Building the agent on this trigger was rejected based on
this measurement, not skipped by assumption.

The read-only search tool (tools/search_corpus.py) was kept: it is correct,
tested, and reusable if a better trigger is found later (for example, an
LLM judging answer completeness instead of a BM25 score).

Verification, however, already proved its value (see above): wrong answers
among those billed dropped from 17% to 8% on the same 30 questions.
