import { describe, expect, it, vi } from 'vitest'

import { RecallGraphApiError, createRecallGraphClient } from './api'

describe('createRecallGraphClient', () => {
  it('checks backend dependencies', async () => {
    const fetcher = vi.fn(async () =>
      Response.json({
        status: 'ready',
        dependencies: {
          database: { ok: true, detail: 'connected' }
        }
      })
    )
    const client = createRecallGraphClient({
      baseUrl: 'http://api.local/',
      fetcher: fetcher as typeof fetch
    })

    await expect(client.checkDependencies()).resolves.toEqual({
      status: 'ready',
      dependencies: {
        database: { ok: true, detail: 'connected' }
      }
    })
    expect(fetcher).toHaveBeenCalledWith(
      'http://api.local/health/dependencies',
      expect.objectContaining({ signal: expect.any(AbortSignal) })
    )
  })

  it('submits a cleaned risk investigation request', async () => {
    const fetcher = vi.fn(async () =>
      Response.json({
        run_id: 'run-1',
        workflow_name: 'risk_investigation.v1',
        status: 'completed',
        question: 'What changed?',
        filters: { source_systems: ['upload'] },
        entity_filters: {},
        trace_id: 'trace-1',
        node_sequence: [],
        plan: [],
        retrieval_query: null,
        retrieved_chunk_ids: [],
        reranked_chunk_ids: [],
        rag_status: null,
        rag_answer: null,
        rag_trace: {},
        citations: [],
        evidence_findings: [],
        risk_score: {},
        citation_audit: {
          status: 'not_run',
          explanation: 'not run',
          prompt_injection_detected: false,
          verifier_result: {}
        },
        draft_summary: null,
        final_summary: null,
        human_review_required: false,
        human_review_reason: null,
        latency_ms: 1,
        local_trace: {
          trace_id: 'trace-1',
          run_id: 'run-1',
          event_count: 0,
          operations: [],
          errors: [],
          events: []
        },
        prompt_versions: {},
        model_versions: {},
        tool_metadata: {},
        errors: []
      })
    )
    const client = createRecallGraphClient({
      baseUrl: 'http://api.local',
      fetcher: fetcher as typeof fetch
    })

    await client.startRiskInvestigation({
      question: 'What changed?',
      source_systems: ['upload'],
      company: '',
      top_k: 3,
      candidate_pool_size: 20
    })

    const [, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit]
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({
      question: 'What changed?',
      source_systems: ['upload'],
      top_k: 3,
      candidate_pool_size: 20
    })
  })

  it('surfaces backend validation errors', async () => {
    const fetcher = vi.fn(async () =>
      Response.json({ detail: 'question must not be blank' }, { status: 422 })
    )
    const client = createRecallGraphClient({
      baseUrl: 'http://api.local',
      fetcher: fetcher as typeof fetch
    })

    await expect(
      client.startRiskInvestigation({
        question: '',
        source_systems: [],
        top_k: 3,
        candidate_pool_size: 20
      })
    ).rejects.toMatchObject({
      name: 'RecallGraphApiError',
      status: 422,
      message: 'question must not be blank'
    })
  })

  it('turns aborted requests into timeout errors', async () => {
    const fetcher = vi.fn(async () => {
      const error = new Error('aborted')
      error.name = 'AbortError'
      throw error
    })
    const client = createRecallGraphClient({
      baseUrl: 'http://api.local',
      fetcher: fetcher as typeof fetch,
      timeoutMs: 10
    })

    await expect(client.checkDependencies()).rejects.toBeInstanceOf(RecallGraphApiError)
    await expect(client.checkDependencies()).rejects.toMatchObject({
      message: 'Request timed out after 10ms',
      status: null
    })
  })
})
