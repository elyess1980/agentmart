# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |
| < 1.0   | :x:                |

## Reporting a Vulnerability

Please do not report security vulnerabilities through public GitHub issues.

Instead, send an email to **elyess1980@users.noreply.github.com** with:

- A description of the vulnerability
- Steps to reproduce it
- The affected version(s)
- Any possible mitigation

We will acknowledge receipt within 48 hours and keep you informed of the remediation timeline.

## Scope

This project is a local, single-user Python application. Out of scope:
- Client secret or API key leakage from `.env` (never commit this file)
- Supply-chain attacks on dependencies (we use pinned versions via `uv.lock`)

Thank you for helping keep this project safe.