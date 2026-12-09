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

Verified (tests passing, 57 tests)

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
• Concurrency: two simultaneous charges with the SAME idempotency key
  produce one transaction and one debit only.
• Manual runs confirmed: balance 10.00 -> 9.95 after one paid answer,
  GET /wallet returns 200 with a key and 401 without.

NOT verified / known limits

• Retrieval is lexical only. Measured on 30 questions over 10 documents:
  Recall@3 = 0.90, Answer hit rate = 0.83, average answer 436 chars.
  5 misses: 2 retrieval (e.g. "harbours" vs "ports"), 2 filtered, 1 sentence.
• USDC floats still exist at the API edges (input config, JSON output);
  all storage and arithmetic use integers.
• Concurrency: two simultaneous charges with DIFFERENT idempotency keys are
  NOT tested; the balance update is read-then-write and could lose an update.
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


