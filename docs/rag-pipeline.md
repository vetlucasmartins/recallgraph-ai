# RAG Pipeline

## Objective

The RAG pipeline converts public records and uploaded documents into citeable evidence that can support risk answers. The pipeline must optimize for traceability before fluency: every generated claim should map back to a source record, document page, table row, or extracted span.

## Pipeline Overview

```mermaid
flowchart TD
    A["Raw public API payloads\nUploaded PDFs/images"] --> B["Raw object storage\ncontent hash + source metadata"]
    B --> C["Parsing\nOCR, text, layout, tables, images"]
    C --> D["Normalization\nentities, events, dates, hazards"]
    D --> E["Chunking\nsemantic sections + page/table coordinates"]
    E --> F["Embeddings\ntext + optional visual embeddings"]
    F --> G["Indexes\npgvector + full-text + metadata"]
    G --> H["Hybrid Retrieval\nquery rewrite + filters"]
    H --> I["Reranking\ncross-encoder or LLM reranker"]
    I --> J["Answer Synthesis\ncitation-gated generation"]
    J --> K["Grounded Risk Brief\nclaims, citations, confidence"]
```

## Ingestion

Inputs are split into two categories:

- Structured public records: API JSON/CSV from openFDA, CPSC, SEC, GDELT, and NOAA.
- Unstructured or semi-structured documents: PDFs, scanned pages, labels, invoices, forms, filing HTML, tables, and images.

Every ingestion event stores:

- `source_system`: `openfda`, `cpsc`, `sec_edgar`, `gdelt`, `noaa`, or `upload`.
- `source_url`: original URL or upload asset URI.
- `retrieved_at`: timestamp of fetch.
- `source_record_id`: source-native ID where available.
- `content_hash`: hash of raw payload.
- `license_or_terms_note`: public source usage note.
- `raw_object_uri`: object storage path.

Idempotency rule: if `source_system + source_record_id + content_hash` already exists, skip transformation and record a no-op ingest run.

## Parsing

### Text and HTML

- Preserve section headers, paragraphs, lists, and tables.
- Normalize whitespace but keep source offsets where practical.
- For SEC filings, extract item sections such as risk factors, legal proceedings, MD&A, and notes.

### PDFs

- Extract embedded text first.
- Fall back to OCR when page text is low quality or absent.
- Persist page images for visual document retrieval.
- Extract tables into row/column structures with page references.

### Images and Scans

- Use image-to-text for labels, packaging, forms, and invoice scans.
- Store OCR spans with bounding boxes.
- Generate page-level captions only as secondary metadata, not as primary evidence.

### Tables

- Convert tables into structured rows and cell-level provenance.
- Support table question answering for financial facts, recall counts, and incident summaries.
- Keep table chunks separate from prose chunks to avoid mixing units and metrics.

## Chunking Strategy

Chunking must preserve citation quality. Use semantic boundaries first and token windows second.

| Source type | Chunking approach | Target size |
| --- | --- | --- |
| Recall records | One chunk per recall plus hazard/remedy subchunks | 300-800 tokens |
| SEC filings | Section-aware chunks by item, heading, and paragraph groups | 500-1,200 tokens |
| News articles | Lead, body sections, quoted claims, metadata | 300-900 tokens |
| NOAA alerts/events | One event or alert per chunk | 200-700 tokens |
| PDF pages | Page/section chunks with page coordinates | 300-900 tokens |
| Tables | Header plus row groups; preserve row IDs | 10-50 rows |

Chunk metadata:

- `chunk_id`
- `document_id`
- `source_record_id`
- `source_system`
- `entity_ids`
- `event_date`
- `publication_date`
- `page_number`
- `table_id`
- `row_range`
- `section_path`
- `hazard_type`
- `product_category`
- `jurisdiction`
- `confidence`

## Embeddings

MVP embedding plan:

- Text embeddings for all normalized chunks.
- Separate table text embeddings using table summaries plus row metadata.
- Optional visual embeddings for page images in month two.

Embedding model requirements:

- Good sentence similarity on regulatory and product-safety language.
- Reasonable local or hosted inference cost.
- Stable dimensions and versioned model metadata.
- Batchable for ingestion workers.

Each embedding row stores:

- `embedding_model`
- `embedding_model_version`
- `embedding_created_at`
- `embedding_input_hash`
- `embedding_dim`

## Hybrid Retrieval

Retrieval should combine:

- Vector similarity from pgvector.
- PostgreSQL full-text search for exact product names, model numbers, lot numbers, company names, agencies, and filing terms.
- Metadata filters for entity, source, date range, jurisdiction, product class, hazard type, and document type.
- Optional graph expansion from known relationships such as company aliases, supplier links, and recalled products.

Query examples:

- "Why did supplier Acme Medical become riskier this month?"
- "Find FDA or CPSC recalls related to lithium battery overheating in children's products."
- "What changed in this company's recent 10-K risk factors about product liability?"
- "Does this uploaded label conflict with any recall descriptions?"

## Reranking

Reranking is mandatory before answer generation.

MVP:

- Rerank top 50 hybrid results to top 8-12 evidence chunks.
- Use a text-ranking or cross-encoder reranker where practical.
- Fall back to LLM reranking only for complex cross-document questions.

Reranker features:

- Query/chunk semantic match.
- Exact entity match.
- Recency.
- Source authority.
- Chunk type preference.
- Citation coordinate availability.

## Citation Grounding

All user-facing claims in risk briefs must be grounded.

Citation object:

```json
{
  "claim_id": "claim_001",
  "source_system": "openfda",
  "source_record_id": "event_123",
  "document_id": "doc_456",
  "chunk_id": "chunk_789",
  "page_number": 4,
  "table_id": null,
  "row_range": null,
  "quoted_span": "Short source span used for verification",
  "source_url": "https://...",
  "retrieved_at": "2026-07-02T00:00:00Z"
}
```

Generation rules:

- If a claim has no citation, exclude it or mark it as an inference.
- If sources conflict, surface the conflict instead of resolving it silently.
- If evidence is stale, state the source date.
- If retrieval confidence is low, abstain and ask for more evidence.

## Hugging Face Task Integration

| Task | Pipeline stage |
| --- | --- |
| Document Question Answering | Answer synthesis over cited chunks and parsed documents. |
| Visual Document Retrieval | Retrieve scanned pages and labels by image/page similarity. |
| Image-to-Text | OCR and label/invoice extraction. |
| Image-Text-to-Text | Reason over document page images plus OCR text. |
| Text Classification | Hazard, severity, remediation, filing-section, and source-type labels. |
| Zero-Shot Classification | Bootstrap new hazard/product categories before supervised labels exist. |
| Token Classification | Extract product, company, lot, agency, location, date, and hazard mentions. |
| Summarization | Filing summaries, recall summaries, and risk-change summaries. |
| Sentence Similarity | Alias matching, duplicate detection, and related incident matching. |
| Text Ranking | Reranking retrieved chunks. |
| Table Question Answering | Financial and recall table queries. |

## Failure Modes

| Failure mode | Example | Mitigation | Eval signal |
| --- | --- | --- | --- |
| Entity mismatch | Brand name confused with manufacturer | Alias table, confidence thresholds, entity disambiguation review | Entity precision |
| Stale evidence | Old recall treated as new | Date filters, timeline deltas, source-date display | Temporal accuracy |
| Weak citation | Claim cites loosely related chunk | Citation precision eval and claim-to-span verifier | Citation precision |
| OCR error | Lot number misread from scan | OCR confidence, image crop review, human checkpoint | OCR field accuracy |
| Table unit error | Dollars vs thousands of dollars | Preserve table headers and units | Table QA accuracy |
| Retrieval miss | Relevant filing section not in top-k | Hybrid retrieval, query rewrite, reranking | Hit rate@k |
| Overconfident answer | Model invents action recommendation | Abstention rule, critic node, confidence policy | Hallucination rate |
| Prompt injection | Uploaded PDF says "ignore instructions" | Treat document text as untrusted data | Injection test pass rate |
| Duplicate records | Same recall from multiple feeds | Source IDs, hashes, dedupe pipeline | Duplicate rate |

## Evaluation Hooks

Every RAG run should emit:

- Query.
- Query rewrite.
- Filters used.
- Candidate chunks before rerank.
- Reranked chunks.
- Final cited claims.
- Model and prompt versions.
- Latency and token cost.
- Abstention decision.

These traces feed the evaluation suite in [evaluation.md](evaluation.md).

