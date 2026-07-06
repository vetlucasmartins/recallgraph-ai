import { expect, test } from '@playwright/test'

const apiBase = 'http://127.0.0.1:8000'

test('analyst can run a mocked investigation and review evidence', async ({ page }) => {
  await page.route(`${apiBase}/health/dependencies`, async (route) => {
    await route.fulfill({
      json: {
        status: 'ready',
        dependencies: {
          database: { ok: true, detail: 'connected' },
          redis: { ok: true, detail: 'connected' },
          object_storage: { ok: true, detail: 'connected' }
        }
      }
    })
  })
  await page.route(`${apiBase}/agents/risk-investigations`, async (route) => {
    await route.fulfill({
      json: {
        run_id: 'run-smoke',
        workflow_name: 'risk_investigation.v1',
        status: 'human_review_required',
        question: 'Should we block the supplier?',
        filters: { source_systems: ['upload'] },
        entity_filters: { company: 'Acme' },
        trace_id: 'trace-smoke',
        node_sequence: [
          'intake',
          'planning',
          'retrieval',
          'evidence_analysis',
          'risk_scoring',
          'citation_audit',
          'report_draft',
          'final_critic',
          'human_review_routing'
        ],
        plan: [],
        retrieval_query: 'Should we block the supplier?',
        retrieved_chunk_ids: ['chunk-smoke'],
        reranked_chunk_ids: ['chunk-smoke'],
        rag_status: 'answered',
        rag_answer: 'Based on cited evidence: Battery overheating was reported.',
        rag_trace: {},
        citations: [
          {
            claim_id: 'claim_001',
            source_system: 'upload',
            source_record_id: 'source-smoke',
            document_asset_id: 'doc-smoke',
            chunk_id: 'chunk-smoke',
            page_number: 3,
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
            chunk_id: 'chunk-smoke',
            trust_boundary: 'untrusted_source_text_used_only_as_evidence'
          }
        ],
        risk_score: {
          score: 0.72,
          confidence: 0.81,
          features: {
            citation_count: 1,
            high_impact_terms: ['block', 'supplier']
          },
          model_name: 'deterministic-risk-placeholder',
          model_version: 'v1'
        },
        citation_audit: {
          status: 'passed',
          explanation: 'supported citation audit passed',
          prompt_injection_detected: false,
          verifier_result: { status: 'supported' }
        },
        draft_summary: 'Draft risk summary: Battery overheating was reported.',
        final_summary: null,
        human_review_required: true,
        human_review_reason: 'high_impact_terms: block, supplier',
        latency_ms: 31.4,
        prompt_versions: {},
        model_versions: {},
        tool_metadata: {},
        errors: []
      }
    })
  })

  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Analyst workspace' })).toBeVisible()

  await page.getByLabel('Question').fill('Should we block the supplier?')
  await page.getByRole('button', { name: /run investigation/i }).click()

  await expect(page.getByText('human_review_required')).toBeVisible()
  await expect(page.getByText('Battery overheating was reported.').first()).toBeVisible()
  await expect(page.getByText('supported citation audit passed')).toBeVisible()

  await page.getByRole('button', { name: 'Request more evidence' }).click()
  await expect(page.getByText('requested_more_evidence')).toBeVisible()
})
