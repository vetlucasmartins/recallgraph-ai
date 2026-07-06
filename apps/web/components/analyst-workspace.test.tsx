import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { AnalystWorkspace } from './analyst-workspace'
import type { InvestigationResponse, RecallGraphClient } from '@/lib/api'

const investigationResponse: InvestigationResponse = {
  run_id: 'run-123',
  workflow_name: 'risk_investigation.v1',
  status: 'human_review_required',
  question: 'Should we block the supplier?',
  filters: { source_systems: ['upload'] },
  entity_filters: { company: 'Acme' },
  trace_id: 'trace-123',
  node_sequence: [
    'intake',
    'planning',
    'retrieval',
    'evidence_analysis',
    'citation_audit',
    'report_draft',
    'final_critic',
    'human_review_routing'
  ],
  plan: [],
  retrieval_query: 'Should we block the supplier?',
  retrieved_chunk_ids: ['chunk-123'],
  reranked_chunk_ids: ['chunk-123'],
  rag_status: 'answered',
  rag_answer: 'Based on cited evidence: Battery overheating was reported.',
  rag_trace: {},
  citations: [
    {
      claim_id: 'claim_001',
      source_system: 'upload',
      source_record_id: 'source-123',
      document_asset_id: 'doc-123',
      chunk_id: 'chunk-123',
      page_number: 2,
      table_id: null,
      row_range: null,
      quoted_span: null,
      supporting_span: 'Battery overheating was reported.',
      source_url: 'https://example.test/source',
      retrieved_at: '2026-07-02T00:00:00Z'
    }
  ],
  evidence_findings: [
    {
      claim_id: 'claim_001',
      summary: 'Battery overheating was reported.',
      chunk_id: 'chunk-123',
      trust_boundary: 'untrusted_source_text_used_only_as_evidence'
    }
  ],
  risk_score: {
    score: 0.7,
    confidence: 0.82,
    features: {
      citation_count: 1,
      high_impact_terms: ['block', 'supplier'],
      severity: 0.7,
      source_reliability: 0.65
    },
    model_name: 'deterministic-risk-quality-scorer',
    model_version: 'v2'
  },
  citation_audit: {
    status: 'passed',
    explanation: 'supported citation audit passed',
    prompt_injection_detected: false,
    verifier_result: {
      status: 'supported',
      overlap_terms: ['battery']
    }
  },
  draft_summary: 'Draft risk summary: Battery overheating was reported.',
  final_summary: null,
  human_review_required: true,
  human_review_reason: 'high_impact_terms: block, supplier',
  latency_ms: 24.2,
  local_trace: {
    trace_id: 'trace-123',
    run_id: 'run-123',
    event_count: 4,
    operations: [
      'api.risk_investigation',
      'risk_investigation.workflow',
      'risk_investigation.node.retrieval',
      'citation.audit'
    ],
    errors: [],
    events: []
  },
  prompt_versions: {},
  model_versions: {},
  tool_metadata: {},
  errors: []
}

describe('AnalystWorkspace', () => {
  it('renders degraded backend state when health fails', async () => {
    render(<AnalystWorkspace client={createClient({ healthRejects: true })} />)

    expect(await screen.findByText('API offline')).toBeInTheDocument()
    expect(screen.getAllByText('Backend unavailable')).toHaveLength(2)
  })

  it('submits an investigation and renders workflow evidence', async () => {
    const user = userEvent.setup()
    const client = createClient()
    render(<AnalystWorkspace client={client} />)

    await screen.findByText('dependencies ready')
    fireEvent.change(screen.getByLabelText('Question'), {
      target: { value: 'Should we block the supplier?' }
    })
    await user.click(screen.getByRole('button', { name: /run investigation/i }))

    await waitFor(() => expect(client.startRiskInvestigation).toHaveBeenCalledTimes(1))
    expect(await screen.findByText('human_review_required')).toBeInTheDocument()
    expect(screen.getAllByText('Battery overheating was reported.')[0]).toBeInTheDocument()
    expect(screen.getByText('supported citation audit passed')).toBeInTheDocument()
    expect(screen.getByText(/high_impact_terms: block, supplier/)).toBeInTheDocument()
    expect(screen.getByText('Risk score features')).toBeInTheDocument()
    expect(screen.getByText('Local trace')).toBeInTheDocument()
    expect(screen.getByText('4 operations')).toBeInTheDocument()
    expect(screen.getByText('risk_investigation.node.retrieval')).toBeInTheDocument()
  })

  it('keeps human review actions local', async () => {
    const user = userEvent.setup()
    render(<AnalystWorkspace client={createClient()} />)

    await user.click(await screen.findByRole('button', { name: /run investigation/i }))
    await user.click(await screen.findByRole('button', { name: 'Approve' }))

    expect(screen.getByText('approved')).toBeInTheDocument()
  })

  it('does not render unsafe citation URL schemes as links', async () => {
    const unsafeResponse = {
      ...investigationResponse,
      citations: investigationResponse.citations.map((citation) => ({
        ...citation,
        source_url: 'javascript:alert(1)'
      }))
    }
    const client = createClient({ investigation: unsafeResponse })
    const user = userEvent.setup()
    render(<AnalystWorkspace client={client} />)

    await user.click(await screen.findByRole('button', { name: /run investigation/i }))

    expect(await screen.findAllByText('javascript:alert(1)')).toHaveLength(2)
    expect(screen.queryByRole('link', { name: 'javascript:alert(1)' })).not.toBeInTheDocument()
  })
})

function createClient({
  healthRejects = false,
  investigation = investigationResponse
}: {
  healthRejects?: boolean
  investigation?: InvestigationResponse
} = {}): RecallGraphClient {
  return {
    checkDependencies: vi.fn(async () => {
      if (healthRejects) {
        throw new Error('Backend unavailable')
      }
      return {
        status: 'ready',
        dependencies: {
          database: { ok: true, detail: 'connected' },
          redis: { ok: true, detail: 'connected' }
        }
      } as const
    }),
    startRiskInvestigation: vi.fn(async () => investigation),
    answerRagQuestion: vi.fn()
  }
}
