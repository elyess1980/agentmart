# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-27

### Added
- Initial public release
- RAG with BM25 retrieval over local corpus
- Optional Groq LLM verification
- Simulated micro-payments with idempotency keys
- API-key authentication (SHA-256 hashed)
- Persistent SQLite wallets and audit log
- Daily LLM call quota
- 82 passing unit and integration tests
- GitHub Actions CI (pytest)
- LICENSE, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY

### Changed
- N/A

### Deprecated
- N/A

### Removed
- N/A

### Fixed
- N/A

### Security
- API keys stored as SHA-256 hashes only
- No real money or blockchain used
- Secrets kept in `.env` (gitignored)