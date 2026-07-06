# Data Sources

## Source Strategy

RecallGraph AI should use real public APIs first and uploaded demo documents second. The first month should implement two or three connectors deeply rather than many shallow connectors.

Recommended MVP connectors:

1. openFDA enforcement reports.
2. CPSC recalls.
3. Uploaded PDFs/images.

SEC EDGAR, GDELT, and NOAA become month-two connectors unless the chosen demo domain requires them earlier.

## Public APIs

| Source | Use | Access pattern | Refresh cadence | Rate-limit assumption |
| --- | --- | --- | --- | --- |
| openFDA enforcement reports | FDA device, food, and drug recall enforcement data. | `https://api.fda.gov/{drug|device|food}/enforcement.json` with search and pagination. | Daily check; source enforcement datasets are commonly updated weekly. | Official openFDA limits: no key 240 requests/min/IP and 1,000/day/IP; with key 240 requests/min/key and 120,000/day/key. |
| CPSC recalls | Consumer product recalls, hazards, remedies, manufacturers, and product descriptions. | SaferProducts REST recall endpoints with JSON output. | Daily check for recent recalls; monthly backfill. | Official page documents API access but not a public numeric limit; use conservative client throttling and caching. |
| SEC EDGAR | Company submissions, 10-K/10-Q/8-K risk disclosures, financial facts. | `data.sec.gov/submissions/CIK##########.json`, companyfacts, companyconcept, filing documents. | Daily for tracked CIKs; nightly backfill for immutable data. | SEC fair-access guidance: max 10 requests/second and declared User-Agent required. |
| GDELT | News volume, themes, locations, media attention, and event context. | DOC/GKG APIs and downloadable data where needed. | Every 6-24 hours for tracked entities. | GDELT states APIs are rate limited; use low-frequency polling, caching, and backoff. |
| NOAA/NWS API | Weather alerts, forecasts, observations, and disruption context. | `https://api.weather.gov` JSON-LD endpoints. | Hourly for active alert zones; daily for historical context. | NWS says rate limit is not public, but responses may be retried after limit clears, often within about 5 seconds. |
| NOAA/NCEI Access Data Service | Historical weather/climate data and incident context. | `.../access/services/data/v1` with dataset, station, date, and format params. | Weekly or on-demand. | Use conservative backoff; dataset availability varies by API. |
| NOAA Storm Events | Historical severe weather events and disruption to commerce. | Bulk CSV/HTTP download. | Monthly or quarterly. | Prefer bulk download over high-volume scraping. |
| Uploaded documents | Product labels, PDFs, scanned invoices, supplier forms, reports. | User upload to object storage. | Event-driven. | Internal limits: file size, file type, page count, and scan status. |

Reference links:

- openFDA API: https://open.fda.gov/apis/
- openFDA authentication and rate limits: https://open.fda.gov/apis/authentication/
- CPSC recalls API: https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information
- SEC EDGAR APIs: https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- SEC fair access: https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data
- GDELT data and APIs: https://www.gdeltproject.org/data.html
- NOAA/NWS API: https://www.weather.gov/documentation/services-web-api
- NOAA/NCEI Access Data Service: https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation
- NOAA Storm Events: https://www.ncei.noaa.gov/stormevents/

## Normalized Schemas

### `source_record`

Raw lineage record for every external or uploaded item.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | UUID | Internal ID. |
| `source_system` | text | `openfda`, `cpsc`, `sec_edgar`, `gdelt`, `noaa`, `upload`. |
| `source_record_id` | text | Source-native ID when available. |
| `source_url` | text | Original URL. |
| `retrieved_at` | timestamp | Fetch time. |
| `published_at` | timestamp | Source publication or event date. |
| `content_hash` | text | Hash of raw payload. |
| `raw_object_uri` | text | S3/MinIO path. |
| `ingest_run_id` | UUID | Connector run. |

### `company`

Companies, manufacturers, importers, brands, suppliers, and public filers.

Important fields:

- `name`
- `normalized_name`
- `aliases`
- `cik`
- `ticker`
- `lei`
- `country`
- `source_confidence`

### `product`

Products, SKUs, models, product families, labels, and product classes.

Important fields:

- `name`
- `normalized_name`
- `brand`
- `model_number`
- `sku`
- `lot_number`
- `product_category`
- `regulated_category`
- `company_id`

### `recall_event`

FDA or CPSC recall/enforcement event.

Important fields:

- `source_system`
- `recall_number`
- `event_id`
- `classification`
- `hazard`
- `reason`
- `remedy`
- `status`
- `distribution_pattern`
- `event_date`
- `initiation_date`
- `report_date`
- `company_id`
- `product_id`

### `document_asset`

Uploaded or downloaded file.

Important fields:

- `asset_type`
- `mime_type`
- `object_uri`
- `sha256`
- `page_count`
- `parse_status`
- `ocr_status`
- `malware_scan_status`
- `uploaded_by`

### `document_chunk`

Retrieval unit with provenance.

Important fields:

- `document_id`
- `source_record_id`
- `chunk_text`
- `chunk_type`
- `section_path`
- `page_number`
- `bbox`
- `table_id`
- `row_range`
- `embedding`
- `metadata`

### `risk_signal`

Atomic evidence-derived risk observation.

Important fields:

- `entity_id`
- `entity_type`
- `signal_type`
- `severity`
- `novelty`
- `velocity`
- `confidence`
- `evidence_chunk_ids`
- `observed_at`
- `explanation`

## Raw vs Processed Storage

### Raw Storage

Store in S3/MinIO:

- Original API responses.
- Filing HTML/PDF files.
- Uploaded PDFs/images.
- Page render images.
- OCR intermediate artifacts if needed.

Raw storage path convention:

```text
s3://recallgraph-raw/{source_system}/{yyyy}/{mm}/{dd}/{content_hash}.{ext}
```

Raw data is immutable. If a source changes, store a new object and link both records through lineage.

### Processed Storage

Store in PostgreSQL:

- Normalized entities and events.
- Parsed text, chunks, table rows, embeddings, and metadata.
- Agent runs, eval results, traces, and risk scores.

Processed records can be regenerated from raw storage.

## Data Lineage

Every final claim should be traceable:

```text
final_claim
  -> citation
  -> document_chunk
  -> parsed artifact
  -> source_record
  -> raw object
  -> source URL
```

Lineage is required for:

- Rebuilding indexes.
- Explaining why a score changed.
- Deleting uploaded data.
- Auditing citations.
- Debugging eval failures.

## Refresh Cadence

| Dataset | MVP cadence | Backfill approach |
| --- | --- | --- |
| openFDA enforcement | Daily recent-window sync | Backfill last 3-5 years for chosen domain. |
| CPSC recalls | Daily recent-window sync | Backfill all records only if API volume is manageable; otherwise 5 years. |
| SEC EDGAR | Manual or daily tracked-CIK sync | Backfill selected companies only. |
| GDELT | 6-24 hour tracked-entity sync | No broad crawl; query tracked entities. |
| NOAA/NWS alerts | Hourly for configured locations | No broad crawl. |
| NOAA Storm Events | Monthly bulk refresh | Use CSV bulk files. |
| Uploaded documents | Event-driven | N/A. |

## Data Quality Checks

- Required fields present.
- Dates parseable and normalized to UTC.
- Entity names normalized and deduplicated.
- Recall status mapped to controlled vocabulary.
- Uploaded file type and size validated.
- OCR confidence recorded.
- Duplicate source records detected by ID and hash.
- Lineage chain complete before indexing.

## Source Caveats

- Public data can lag actual events.
- Agency terminology differs across sources.
- Company names may refer to brands, legal entities, importers, or manufacturers.
- News signals can be noisy and should not directly drive high-confidence risk scores.
- Weather data is contextual unless directly tied to an entity location or supply route.

