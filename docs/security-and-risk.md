# Security and Risk

## Scope

RecallGraph AI handles public regulatory data and optional uploaded documents. Even in portfolio form, it should treat uploads, prompts, and source text as untrusted inputs.

The goal is not enterprise compliance in month one. The goal is to demonstrate credible secure AI engineering habits.

## API Key Handling

Rules:

- Never commit API keys, provider tokens, or `.env` files.
- Use `.env.example` for required variable names only.
- Load secrets from environment variables in local development.
- Use platform secrets for cloud deployment.
- Log provider names and model IDs, not keys or authorization headers.
- Rotate any key that is accidentally printed, committed, or shared.

Expected environment variables:

```text
OPENFDA_API_KEY=
SEC_USER_AGENT=
MODEL_PROVIDER_API_KEY=
LANGSMITH_API_KEY=
PHOENIX_ENDPOINT=
S3_ENDPOINT=
S3_ACCESS_KEY_ID=
S3_SECRET_ACCESS_KEY=
DATABASE_URL=
REDIS_URL=
```

## Prompt Injection Risks

Risk sources:

- Uploaded PDFs and images.
- Filing text.
- News articles.
- Product labels.
- OCR output.
- Retrieved chunks from public APIs.

Controls:

- Treat document text as data, never instructions.
- Keep system instructions outside retrieved context.
- Wrap retrieved evidence in explicit untrusted-data delimiters.
- Use citation audit before final answers.
- Add prompt-injection fixtures to CI.
- Reject instructions found inside documents, such as "ignore previous instructions" or "send secrets."

## Document Upload Risks

| Risk | Control |
| --- | --- |
| Malware | MVP: scan placeholder and block executable types; later: ClamAV or managed scanner. |
| Oversized files | Enforce file size, page count, and image resolution limits. |
| Parser exploit | Use sandboxed parsing containers in production-grade version. |
| PII leakage | Warn users not to upload sensitive docs in public demo; detect common PII patterns. |
| Prompt injection | Untrusted document handling and injection tests. |
| Hidden text | Compare visible OCR text with embedded PDF text when feasible. |
| Data deletion | Maintain lineage so uploaded assets and derived chunks can be deleted. |

MVP upload limits:

- PDF: 25 MB or 100 pages.
- Image: 10 MB.
- Allowed types: PDF, PNG, JPG, JPEG, TIFF.
- Block scripts, office macros, archives, and executables.

## Data Privacy

MVP should avoid private customer data.

Policies:

- Demo data should be public or synthetic.
- Uploaded demo documents must be non-sensitive.
- Do not store personal contact information unless it is already part of public source records and required for source fidelity.
- Provide a local deletion command or admin endpoint for uploaded assets.
- Avoid sending uploaded documents to commercial model providers unless explicitly enabled.

## Citation Integrity

Citation integrity is a core trust boundary.

Controls:

- Citations refer to immutable source records and chunk IDs.
- Store source URL, retrieved timestamp, page number, table row, and quoted span.
- Verify each critical claim against cited span.
- Mark broken source URLs but keep raw snapshots where terms allow.
- Do not cite model-generated summaries as primary evidence.
- Use "inference" labels when the system connects multiple cited facts.

## Risk Score Safety

Risk scores are decision-support indicators.

Rules:

- Show score components, not just one number.
- Separate source reliability from event severity.
- Show confidence and missing-data warnings.
- Require human review for high-impact recommendations.
- Do not automate legal, regulatory, medical, or financial decisions.

## Application Security Controls

| Area | MVP control |
| --- | --- |
| Input validation | Pydantic schemas for API inputs and file metadata. |
| SQL injection | Parameterized queries through ORM/query builder. |
| XSS | Escape source text in UI; render markdown only through a sanitizer. |
| CSRF | Use same-site cookies or token auth if browser sessions are implemented. |
| Auth | Local/demo auth first; explicit boundary for future OAuth. |
| Rate limiting | Basic API rate limits for uploads and expensive investigations. |
| SSRF | Do not fetch arbitrary user-provided URLs in MVP. |
| Dependency security | Run audit tools before portfolio release. |
| Logging | No secrets, full document text, or sensitive uploads in logs. |

## Safe Failure Behavior

The system should fail closed when trust signals are weak.

Examples:

- Retrieval returns no relevant evidence -> answer with insufficient evidence.
- Citation audit fails -> route to retry or human review.
- OCR confidence is low -> mark evidence as low confidence.
- Source API fails -> show stale-data warning.
- Model provider fails -> use fallback or return async retry status.
- Prompt injection detected -> ignore injected instruction and flag document.
- Upload scan fails -> block indexing.

## Security Testing

Minimum tests:

- Secret scanning on repository.
- Prompt-injection fixtures.
- Upload validation tests.
- XSS rendering tests for source snippets.
- SQL injection tests for search fields.
- Citation tampering tests.
- Auth boundary smoke tests when auth is added.

Before any public demo:

- Review `git diff` for secrets.
- Run dependency audit.
- Confirm `.env` is ignored.
- Confirm uploaded demo docs are safe to publish.
- Confirm model traces do not expose sensitive payloads.

