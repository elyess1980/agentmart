# AgentMart

AgentMart is a local prototype for selling cited answers to AI agents using simulated micro-payments.

## Version 1 goal

The first version proves this flow:
question then simulated payment then RAG retrieval then cited answer then audit log.

## Current design choice

Version 1 does not include a multi-agent runtime yet.
The agents, orchestration, and tools folders will be added later,
after the RAG and simulated payment flow is working and tested.

## Python and environment

This project uses Python 3.12, uv, and a local .venv managed by uv.
Run all commands through uv, for example: uv run python --version

## Secrets

Never commit .env to Git. Use .env.example as a safe template.
