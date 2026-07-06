export type FetchLike = typeof fetch

export type HealthStatus = 'ready' | 'degraded' | 'offline'

export type DependencyCheck = {
  ok: boolean
  detail: string
}

export type HealthDependenciesResponse = {
  status: 'ready' | 'degraded'
  dependencies: Record<string, DependencyCheck>
}

export type InvestigationRequest = {
  question: string
  source_systems: string[]
  company?: string
  product?: string
  entity?: string
  top_k: number
  candidate_pool_size: number
}

export type RagAnswerRequest = {
  question: string
  source_systems: string[]
  top_k: number
  candidate_pool_size: number
}

export type Citation = {
  claim_id: string
  source_system: string | null
  source_record_id: string | null
  document_asset_id: string | null
  chunk_id: string
  page_number: number | null
  table_id: string | null
  row_range: string | null
  quoted_span: string | null
  supporting_span: string | null
  source_url: string | null
  retrieved_at: string | null
}

export type CitationAudit = {
  status: 'not_run' | 'passed' | 'failed'
  explanation: string
  prompt_injection_detected: boolean
  verifier_result: Record<string, unknown>
}

export type EvidenceFinding = {
  claim_id: string
  summary: string
  chunk_id: string
  trust_boundary: string
}

export type RiskScore = {
  score?: number
  confidence?: number
  features?: Record<string, unknown>
  model_name?: string
  model_version?: string
}

export type LocalTraceMetadata = {
  trace_id: string
  run_id: string | null
  event_count: number
  operations: string[]
  errors: Array<Record<string, unknown>>
  events: Array<Record<string, unknown>>
}

export type InvestigationResponse = {
  run_id: string
  workflow_name: string
  status:
    | 'running'
    | 'completed'
    | 'human_review_required'
    | 'insufficient_evidence'
    | 'failed'
  question: string
  filters: Record<string, string[]>
  entity_filters: Record<string, string>
  trace_id: string
  node_sequence: string[]
  plan: Array<Record<string, unknown>>
  retrieval_query: string | null
  retrieved_chunk_ids: string[]
  reranked_chunk_ids: string[]
  rag_status: string | null
  rag_answer: string | null
  rag_trace: Record<string, unknown>
  citations: Citation[]
  evidence_findings: EvidenceFinding[]
  risk_score: RiskScore
  citation_audit: CitationAudit
  draft_summary: string | null
  final_summary: string | null
  human_review_required: boolean
  human_review_reason: string | null
  latency_ms: number
  local_trace: LocalTraceMetadata
  prompt_versions: Record<string, string>
  model_versions: Record<string, string>
  tool_metadata: Record<string, unknown>
  errors: string[]
}

export type RagAnswerResponse = {
  status: 'answered' | 'insufficient_evidence'
  answer: string
  citations: Citation[]
  trace: Record<string, unknown>
}

export type RecallGraphClient = {
  checkDependencies: () => Promise<HealthDependenciesResponse>
  startRiskInvestigation: (request: InvestigationRequest) => Promise<InvestigationResponse>
  answerRagQuestion: (request: RagAnswerRequest) => Promise<RagAnswerResponse>
}

export class RecallGraphApiError extends Error {
  status: number | null
  endpoint: string

  constructor(message: string, { status, endpoint }: { status: number | null; endpoint: string }) {
    super(message)
    this.name = 'RecallGraphApiError'
    this.status = status
    this.endpoint = endpoint
  }
}

type ClientOptions = {
  baseUrl?: string
  fetcher?: FetchLike
  timeoutMs?: number
}

const DEFAULT_TIMEOUT_MS = 15_000

export function createRecallGraphClient(options: ClientOptions = {}): RecallGraphClient {
  const baseUrl = normalizeBaseUrl(
    options.baseUrl ?? process.env.NEXT_PUBLIC_RECALLGRAPH_API_URL ?? 'http://127.0.0.1:8000'
  )
  const fetcher = options.fetcher ?? fetch
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS

  return {
    checkDependencies: () =>
      requestJson<HealthDependenciesResponse>({
        baseUrl,
        endpoint: '/health/dependencies',
        fetcher,
        timeoutMs
      }),
    startRiskInvestigation: (request) =>
      requestJson<InvestigationResponse>({
        baseUrl,
        endpoint: '/agents/risk-investigations',
        fetcher,
        timeoutMs,
        init: {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify(cleanPayload(request))
        }
      }),
    answerRagQuestion: (request) =>
      requestJson<RagAnswerResponse>({
        baseUrl,
        endpoint: '/rag/answer',
        fetcher,
        timeoutMs,
        init: {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify(cleanPayload(request))
        }
      })
  }
}

function normalizeBaseUrl(baseUrl: string): string {
  return baseUrl.replace(/\/+$/, '')
}

function cleanPayload<T extends Record<string, unknown>>(payload: T): T {
  return Object.fromEntries(
    Object.entries(payload).filter(([, value]) => {
      if (value === undefined || value === null) {
        return false
      }
      if (typeof value === 'string') {
        return value.trim().length > 0
      }
      if (Array.isArray(value)) {
        return value.length > 0
      }
      return true
    })
  ) as T
}

async function requestJson<T>({
  baseUrl,
  endpoint,
  fetcher,
  timeoutMs,
  init
}: {
  baseUrl: string
  endpoint: string
  fetcher: FetchLike
  timeoutMs: number
  init?: RequestInit
}): Promise<T> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), timeoutMs)

  try {
    const response = await fetcher(`${baseUrl}${endpoint}`, {
      ...init,
      signal: controller.signal
    })
    if (!response.ok) {
      const detail = await safeErrorMessage(response)
      throw new RecallGraphApiError(detail || `RecallGraph API returned ${response.status}`, {
        status: response.status,
        endpoint
      })
    }
    return (await response.json()) as T
  } catch (error) {
    if (isAbortError(error)) {
      throw new RecallGraphApiError(`Request timed out after ${timeoutMs}ms`, {
        status: null,
        endpoint
      })
    }
    if (error instanceof RecallGraphApiError) {
      throw error
    }
    throw new RecallGraphApiError(error instanceof Error ? error.message : 'Network request failed', {
      status: null,
      endpoint
    })
  } finally {
    clearTimeout(timeout)
  }
}

async function safeErrorMessage(response: Response): Promise<string | null> {
  try {
    const payload = (await response.json()) as { detail?: unknown; message?: unknown }
    const detail = payload.detail ?? payload.message
    if (typeof detail === 'string') {
      return detail
    }
    if (Array.isArray(detail)) {
      return detail.map((item) => String(item)).join('; ')
    }
  } catch {
    return null
  }
  return null
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException
    ? error.name === 'AbortError'
    : error instanceof Error && error.name === 'AbortError'
}
