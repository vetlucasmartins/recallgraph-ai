'use client'

import {
  CheckCircle2,
  FileSearch,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  XCircle
} from 'lucide-react'
import { FormEvent, useEffect, useMemo, useState } from 'react'

import type {
  Citation,
  HealthDependenciesResponse,
  InvestigationRequest,
  InvestigationResponse,
  RecallGraphClient
} from '@/lib/api'

type ReviewStatus = 'pending' | 'approved' | 'rejected' | 'requested_more_evidence'

const SOURCE_SYSTEMS = ['upload', 'openfda', 'cpsc', 'sec_edgar', 'gdelt', 'noaa'] as const

const DEFAULT_REQUEST: InvestigationRequest = {
  question: 'What changed for the battery overheating issue?',
  source_systems: ['upload'],
  top_k: 3,
  candidate_pool_size: 20
}

export function AnalystWorkspace({ client }: { client: RecallGraphClient }) {
  const [request, setRequest] = useState<InvestigationRequest>(DEFAULT_REQUEST)
  const [health, setHealth] = useState<HealthDependenciesResponse | null>(null)
  const [healthError, setHealthError] = useState<string | null>(null)
  const [result, setResult] = useState<InvestigationResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [reviewStatus, setReviewStatus] = useState<ReviewStatus>('pending')

  useEffect(() => {
    let active = true
    client
      .checkDependencies()
      .then((response) => {
        if (active) {
          setHealth(response)
          setHealthError(null)
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setHealth(null)
          setHealthError(caught instanceof Error ? caught.message : 'Backend unavailable')
        }
      })
    return () => {
      active = false
    }
  }, [client])

  const healthTone = health?.status ?? (healthError ? 'offline' : 'degraded')

  async function submitInvestigation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsSubmitting(true)
    setError(null)
    setReviewStatus('pending')
    try {
      const response = await client.startRiskInvestigation({
        ...request,
        question: request.question.trim()
      })
      setResult(response)
    } catch (caught) {
      setResult(null)
      setError(caught instanceof Error ? caught.message : 'Investigation request failed')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="workspace">
      <div className="workspace-shell">
        <header className="workspace-header">
          <div>
            <p className="workspace-kicker">RecallGraph AI</p>
            <h1 className="workspace-title">Analyst workspace</h1>
          </div>
          <div className="workspace-status" aria-live="polite">
            <span className="status-pill" data-tone={healthTone}>
              <ShieldAlert aria-hidden="true" />
              API {healthTone}
            </span>
            {health ? <DependencySummary health={health} /> : null}
          </div>
        </header>

        <InvestigationForm
          request={request}
          disabled={isSubmitting}
          onChange={setRequest}
          onSubmit={submitInvestigation}
        />

        <section className="results-area" aria-live="polite">
          {error ? (
            <div className="error-box" role="alert">
              <h2>Investigation failed</h2>
              <p>{error}</p>
            </div>
          ) : null}

          {!result && !error ? (
            <div className="empty-state">
              <div>
                <h2>{healthError ? 'Backend unavailable' : 'Ready for investigation'}</h2>
                <p>{healthError ?? 'Submit a bounded question to render workflow evidence.'}</p>
              </div>
            </div>
          ) : null}

          {result ? (
            <InvestigationResult
              result={result}
              reviewStatus={reviewStatus}
              onReviewStatusChange={setReviewStatus}
            />
          ) : null}
        </section>
      </div>
    </main>
  )
}

function DependencySummary({ health }: { health: HealthDependenciesResponse }) {
  const failing = Object.entries(health.dependencies).filter(([, check]) => !check.ok)
  if (failing.length === 0) {
    return (
      <span className="status-pill" data-tone="ready">
        <CheckCircle2 aria-hidden="true" />
        dependencies ready
      </span>
    )
  }
  return (
    <span className="status-pill" data-tone="degraded">
      <ShieldAlert aria-hidden="true" />
      {failing.length} degraded
    </span>
  )
}

function InvestigationForm({
  request,
  disabled,
  onChange,
  onSubmit
}: {
  request: InvestigationRequest
  disabled: boolean
  onChange: (request: InvestigationRequest) => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
}) {
  function update<K extends keyof InvestigationRequest>(key: K, value: InvestigationRequest[K]) {
    onChange({ ...request, [key]: value })
  }

  function toggleSourceSystem(sourceSystem: string) {
    const selected = new Set(request.source_systems)
    if (selected.has(sourceSystem)) {
      selected.delete(sourceSystem)
    } else {
      selected.add(sourceSystem)
    }
    update('source_systems', Array.from(selected))
  }

  return (
    <form className="investigation-form" onSubmit={onSubmit}>
      <div className="field-group">
        <label className="field-label" htmlFor="question">
          Question
        </label>
        <textarea
          id="question"
          className="text-area"
          value={request.question}
          onChange={(event) => update('question', event.target.value)}
          required
          maxLength={500}
          disabled={disabled}
        />
      </div>

      <fieldset className="field-group">
        <legend className="field-label">Source systems</legend>
        <div className="checkbox-grid">
          {SOURCE_SYSTEMS.map((sourceSystem) => (
            <label className="checkbox-row" key={sourceSystem}>
              <input
                type="checkbox"
                checked={request.source_systems.includes(sourceSystem)}
                onChange={() => toggleSourceSystem(sourceSystem)}
                disabled={disabled}
              />
              {sourceSystem}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="form-grid">
        <div className="field-group">
          <label className="field-label" htmlFor="company">
            Company
          </label>
          <input
            id="company"
            className="text-input"
            value={request.company ?? ''}
            onChange={(event) => update('company', event.target.value)}
            maxLength={200}
            disabled={disabled}
          />
        </div>
        <div className="field-group">
          <label className="field-label" htmlFor="product">
            Product
          </label>
          <input
            id="product"
            className="text-input"
            value={request.product ?? ''}
            onChange={(event) => update('product', event.target.value)}
            maxLength={200}
            disabled={disabled}
          />
        </div>
      </div>

      <div className="field-group">
        <label className="field-label" htmlFor="entity">
          Entity
        </label>
        <input
          id="entity"
          className="text-input"
          value={request.entity ?? ''}
          onChange={(event) => update('entity', event.target.value)}
          maxLength={200}
          disabled={disabled}
        />
      </div>

      <div className="form-grid">
        <div className="field-group">
          <label className="field-label" htmlFor="top-k">
            Top K
          </label>
          <input
            id="top-k"
            className="number-input"
            type="number"
            min={1}
            max={20}
            value={request.top_k}
            onChange={(event) => update('top_k', Number(event.target.value))}
            disabled={disabled}
          />
        </div>
        <div className="field-group">
          <label className="field-label" htmlFor="candidate-pool">
            Candidate pool
          </label>
          <input
            id="candidate-pool"
            className="number-input"
            type="number"
            min={1}
            max={100}
            value={request.candidate_pool_size}
            onChange={(event) => update('candidate_pool_size', Number(event.target.value))}
            disabled={disabled}
          />
        </div>
      </div>

      <div className="button-row">
        <button className="button button-primary" type="submit" disabled={disabled}>
          {disabled ? <Loader2 aria-hidden="true" /> : <Search aria-hidden="true" />}
          {disabled ? 'Running' : 'Run investigation'}
        </button>
      </div>
    </form>
  )
}

function InvestigationResult({
  result,
  reviewStatus,
  onReviewStatusChange
}: {
  result: InvestigationResponse
  reviewStatus: ReviewStatus
  onReviewStatusChange: (status: ReviewStatus) => void
}) {
  const facts = useMemo(
    () =>
      result.evidence_findings.map((finding) => finding.summary).filter((summary) => summary.trim()),
    [result.evidence_findings]
  )
  const missingEvidence = [
    ...result.errors,
    result.status === 'insufficient_evidence' ? 'Workflow returned insufficient evidence.' : null,
    result.citation_audit.status === 'failed' ? result.citation_audit.explanation : null
  ].filter(Boolean) as string[]

  return (
    <>
      <section className="result-grid" aria-label="Workflow status">
        <Metric label="Status" value={result.status} tone={result.status} />
        <Metric label="Audit" value={result.citation_audit.status} tone={result.citation_audit.status} />
        <Metric label="Latency" value={`${Math.round(result.latency_ms)} ms`} />
        <Metric label="Trace ID" value={result.trace_id} />
      </section>

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Node sequence</h2>
          <span className="mini-pill">{result.workflow_name}</span>
        </div>
        <div className="panel-body">
          <ol className="node-list">
            {result.node_sequence.map((node) => (
              <li key={node}>{node}</li>
            ))}
          </ol>
        </div>
      </section>

      <LocalTracePanel result={result} />

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Risk brief</h2>
          {result.human_review_required ? (
            <span className="mini-pill" data-tone="human_review_required">
              human review
            </span>
          ) : null}
        </div>
        <div className="panel-body summary-grid">
          <SummaryBlock title="Facts" items={facts} fallback="No cited facts returned." />
          <SummaryBlock
            title="Inferences"
            items={[result.draft_summary ?? result.rag_answer ?? ''].filter(Boolean)}
            fallback="No draft inference returned."
          />
          <SummaryBlock
            title="Recommendations"
            items={[
              result.human_review_required
                ? 'Hold for human review before relying on the draft.'
                : 'No backend recommendation emitted in this MVP.'
            ]}
          />
          <SummaryBlock
            title="Missing evidence"
            items={missingEvidence}
            fallback="No missing-evidence warning returned."
          />
        </div>
      </section>

      <EvidencePanel citations={result.citations} />

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Citation audit</h2>
          <span className="mini-pill" data-tone={result.citation_audit.status}>
            {result.citation_audit.status}
          </span>
        </div>
        <div className="panel-body">
          <p>{result.citation_audit.explanation}</p>
          <pre className="json-block">
            {JSON.stringify(result.citation_audit.verifier_result, null, 2)}
          </pre>
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Risk score features</h2>
          <span className="mini-pill">
            score {formatNumber(result.risk_score.score)}
          </span>
        </div>
        <div className="panel-body">
          <pre className="json-block">{JSON.stringify(result.risk_score, null, 2)}</pre>
        </div>
      </section>

      <HumanReviewPanel
        result={result}
        reviewStatus={reviewStatus}
        facts={facts}
        missingEvidence={missingEvidence}
        onReviewStatusChange={onReviewStatusChange}
      />
    </>
  )
}

function LocalTracePanel({ result }: { result: InvestigationResponse }) {
  const operations = result.local_trace?.operations ?? []
  const errors = result.local_trace?.errors ?? []
  return (
    <section className="panel">
      <div className="panel-header">
        <h2 className="panel-title">Local trace</h2>
        <span className="mini-pill">{result.local_trace?.event_count ?? 0} operations</span>
      </div>
      <div className="panel-body">
        <div className="review-grid">
          <ReviewBlock
            title="Trace"
            items={[result.local_trace?.trace_id ?? result.trace_id]}
            fallback={result.trace_id}
          />
          <ReviewBlock
            title="Operations"
            items={operations.slice(0, 12)}
            fallback="No local trace operations returned."
          />
          <ReviewBlock
            title="Errors"
            items={errors.map((error) => JSON.stringify(error))}
            fallback="No trace errors recorded."
          />
        </div>
      </div>
    </section>
  )
}

function Metric({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className="metric">
      <span className="metric-label">{label}</span>
      <span className="metric-value">
        {tone ? (
          <span className="mini-pill" data-tone={tone}>
            {value}
          </span>
        ) : (
          value
        )}
      </span>
    </div>
  )
}

function SummaryBlock({
  title,
  items,
  fallback
}: {
  title: string
  items: string[]
  fallback?: string
}) {
  const visibleItems = items.filter((item) => item.trim())
  return (
    <div className="summary-block">
      <h3>{title}</h3>
      {visibleItems.length > 0 ? (
        <ul className="text-list">
          {visibleItems.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p>{fallback}</p>
      )}
    </div>
  )
}

function EvidencePanel({ citations }: { citations: Citation[] }) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h2 className="panel-title">Evidence</h2>
        <span className="mini-pill">{citations.length} citations</span>
      </div>
      <div className="panel-body">
        {citations.length === 0 ? (
          <p>No cited evidence returned.</p>
        ) : (
          <>
            <div className="desktop-evidence">
              <table className="evidence-table">
                <thead>
                  <tr>
                    <th>Claim</th>
                    <th>Source</th>
                    <th>Source record</th>
                    <th>Document</th>
                    <th>Chunk</th>
                    <th>Page/table</th>
                    <th>Supporting span</th>
                    <th>URL</th>
                  </tr>
                </thead>
                <tbody>
                  {citations.map((citation) => (
                    <tr key={`${citation.claim_id}-${citation.chunk_id}`}>
                      <td>{citation.claim_id}</td>
                      <td>{citation.source_system ?? '-'}</td>
                      <td>{citation.source_record_id ?? '-'}</td>
                      <td>{citation.document_asset_id ?? '-'}</td>
                      <td>{citation.chunk_id}</td>
                      <td>{formatCoordinates(citation)}</td>
                      <td className="supporting-span">
                        {citation.supporting_span ?? citation.quoted_span ?? '-'}
                      </td>
                      <td>{renderSourceUrl(citation.source_url)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mobile-evidence">
              {citations.map((citation) => (
                <article className="evidence-card" key={`${citation.claim_id}-${citation.chunk_id}`}>
                  <dl>
                    <dt>Claim</dt>
                    <dd>{citation.claim_id}</dd>
                    <dt>Source</dt>
                    <dd>{citation.source_system ?? '-'}</dd>
                    <dt>Source record</dt>
                    <dd>{citation.source_record_id ?? '-'}</dd>
                    <dt>Document</dt>
                    <dd>{citation.document_asset_id ?? '-'}</dd>
                    <dt>Chunk</dt>
                    <dd>{citation.chunk_id}</dd>
                    <dt>Page/table</dt>
                    <dd>{formatCoordinates(citation)}</dd>
                    <dt>Span</dt>
                    <dd>{citation.supporting_span ?? citation.quoted_span ?? '-'}</dd>
                    <dt>URL</dt>
                    <dd>{renderSourceUrl(citation.source_url)}</dd>
                  </dl>
                </article>
              ))}
            </div>
          </>
        )}
      </div>
    </section>
  )
}

function HumanReviewPanel({
  result,
  reviewStatus,
  facts,
  missingEvidence,
  onReviewStatusChange
}: {
  result: InvestigationResponse
  reviewStatus: ReviewStatus
  facts: string[]
  missingEvidence: string[]
  onReviewStatusChange: (status: ReviewStatus) => void
}) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h2 className="panel-title">Human review</h2>
        <span className="mini-pill" data-tone={reviewStatus}>
          {reviewStatus}
        </span>
      </div>
      <div className="panel-body">
        <div className="review-grid">
          <ReviewBlock title="Facts" items={facts} fallback="No cited facts available." />
          <ReviewBlock
            title="Inferences"
            items={[result.final_summary ?? result.draft_summary ?? result.rag_answer ?? ''].filter(Boolean)}
            fallback="No summary available."
          />
          <ReviewBlock
            title="Recommendations"
            items={[
              result.human_review_required
                ? `Review required: ${result.human_review_reason ?? 'workflow flagged review'}`
                : 'No blocking review reason returned.'
            ]}
            fallback="No review recommendation available."
          />
          <ReviewBlock
            title="Missing evidence"
            items={missingEvidence}
            fallback="No missing evidence recorded."
          />
        </div>
        <div className="button-row" style={{ marginTop: 14 }}>
          <button
            className="button button-secondary"
            type="button"
            onClick={() => onReviewStatusChange('approved')}
          >
            <CheckCircle2 aria-hidden="true" />
            Approve
          </button>
          <button
            className="button button-danger"
            type="button"
            onClick={() => onReviewStatusChange('rejected')}
          >
            <XCircle aria-hidden="true" />
            Reject
          </button>
          <button
            className="button button-warning"
            type="button"
            onClick={() => onReviewStatusChange('requested_more_evidence')}
          >
            <FileSearch aria-hidden="true" />
            Request more evidence
          </button>
          <button
            className="button button-secondary"
            type="button"
            onClick={() => onReviewStatusChange('pending')}
          >
            <RefreshCw aria-hidden="true" />
            Reset
          </button>
        </div>
      </div>
    </section>
  )
}

function ReviewBlock({
  title,
  items,
  fallback
}: {
  title: string
  items: string[]
  fallback: string
}) {
  const visibleItems = items.filter((item) => item.trim())
  return (
    <div className="review-block">
      <h3>{title}</h3>
      {visibleItems.length > 0 ? (
        <ul className="text-list">
          {visibleItems.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p>{fallback}</p>
      )}
    </div>
  )
}

function formatCoordinates(citation: Citation): string {
  const parts = [
    citation.page_number ? `p.${citation.page_number}` : null,
    citation.table_id ? `table ${citation.table_id}` : null,
    citation.row_range ? `rows ${citation.row_range}` : null
  ].filter(Boolean)
  return parts.length > 0 ? parts.join(' / ') : '-'
}

function renderSourceUrl(sourceUrl: string | null) {
  if (!sourceUrl) {
    return '-'
  }
  if (!isSafeHttpUrl(sourceUrl)) {
    return sourceUrl
  }
  return <a href={sourceUrl}>{sourceUrl}</a>
}

function isSafeHttpUrl(sourceUrl: string): boolean {
  try {
    const parsed = new URL(sourceUrl)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:'
  } catch {
    return false
  }
}

function formatNumber(value: unknown): string {
  return typeof value === 'number' ? value.toFixed(2) : '-'
}
