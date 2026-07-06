# Security Policy

## Scope

RecallGraph AI is a deterministic local portfolio project. It is not a hosted
production service and should not be used for legal, regulatory, medical,
financial, or safety decisions.

The repository is designed to be published without secrets or private data.
Demo data must remain public, synthetic, or recorded fixture data that is safe
to share.

## Reporting Security Issues

If this repository is published, report security issues through the GitHub
repository's private vulnerability reporting flow when enabled. If private
reporting is not enabled, open a minimal issue that describes the affected area
without posting secrets, exploit payloads, private data, or vulnerable
credentials.

## Local Security Checks

Run from the repository root before publishing or sharing:

```bash
apps/api/.venv/bin/python -m recallgraph_api.security.secret_scan . --json
apps/api/.venv/bin/python -m recallgraph_api.release.checks --include-docker
```

Expected secret-scan output for a clean repository is:

```json
[]
```

## Secret Handling

- Do not commit `.env` files.
- Do not commit API keys, provider tokens, SEC User-Agent values with personal
  contact information, database passwords, object-storage credentials, or model
  provider credentials.
- Use `.env.example` for variable names only.
- Rotate any credential that is accidentally committed or shared.

## Data Handling

- Keep demo documents public or synthetic.
- Do not upload private customer documents, regulated data, private emails,
  payment data, credentials, or personal contact records.
- Treat uploaded and retrieved source text as untrusted evidence data.

## Known Portfolio Limits

This project currently has deterministic local guardrails, not production
security controls. In particular, production auth, rate limiting, malware
scanning, sandboxed parsing, external telemetry, hosted model calls, and cloud
deployment hardening remain outside the current portfolio release.
