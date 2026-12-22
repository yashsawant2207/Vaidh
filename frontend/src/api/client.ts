export type ClientId = 'matter-a' | 'matter-b'
export type ReplyVersion = 'v1' | 'v2'

export interface AppState {
  active_client: ClientId
  active_reply_version: ReplyVersion
  simulate_model_failure: boolean
  cache_entries: number
}

export interface SourceRef {
  kind: 'pdf' | 'corpus' | 'transcript' | 'upload'
  document_id: string
  version_id?: string
  page?: number
  offset_start?: number
  offset_end?: number
  exact_text?: string
  label?: string
  superseded_by?: string | null
  title?: string
}

export interface SourceContentResponse {
  kind: 'pdf' | 'corpus' | 'transcript' | 'upload'
  document_id: string
  version_id?: string
  title?: string
  scope: string
  page?: number
  total_pages?: number
  text: string
  offset_start?: number | null
  offset_end?: number | null
  page_image_base64?: string | null
  superseded_by?: string | null
  superseded_message?: string | null
  extraction_method?: string
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const data = await res.json()
      detail = data.detail ? (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)) : detail
    } catch {
      // keep status text
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  getState: () => fetchJson<AppState>('/api/system/state'),
  updateState: (patch: Partial<Pick<AppState, 'active_client' | 'active_reply_version' | 'simulate_model_failure'>>) =>
    fetchJson<AppState>('/api/system/state', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    }),
  resetDemo: () => fetchJson<AppState>('/api/system/reset', { method: 'POST' }),
  getAuditLog: (limit = 100) => fetchJson<any>(`/api/system/audit-log?limit=${limit}`),
  getMetrics: () => fetchJson<Record<string, any>>('/api/system/metrics'),

  // Documents (Task 1)
  listDocuments: () => fetchJson<any>('/api/documents/list'),
  listUploads: () => fetchJson<{ files: any[]; unreadable_count: number }>('/api/documents/uploads'),
  deleteUpload: (uploadId: string) =>
    fetchJson<any>(`/api/documents/uploads/${encodeURIComponent(uploadId)}`, { method: 'DELETE' }),
  diffDocumentVersions: (documentId = 'matter-a-response', fromVersion = 'v1', toVersion = 'v2') =>
    fetchJson<any>(
      `/api/documents/diff?document_id=${encodeURIComponent(documentId)}&from_version=${encodeURIComponent(fromVersion)}&to_version=${encodeURIComponent(toVersion)}`
    ),
  getSource: (ref: SourceRef) => {
    const params = new URLSearchParams()
    params.set('kind', ref.kind)
    params.set('document_id', ref.document_id)
    if (ref.version_id) params.set('version_id', ref.version_id)
    if (ref.page !== undefined) params.set('page', String(ref.page))
    if (ref.offset_start !== undefined) params.set('offset_start', String(ref.offset_start))
    if (ref.offset_end !== undefined) params.set('offset_end', String(ref.offset_end))
    return fetchJson<SourceContentResponse>(`/api/documents/source?${params.toString()}`)
  },
  uploadDocument: (formData: FormData) =>
    fetchJson<any>('/api/documents/upload', {
      method: 'POST',
      body: formData,
    }),

  // Search (Tasks 2 & 3)
  searchQuery: (body: {
    question: string
    method: 'sparse' | 'dense' | 'hybrid' | 'hybrid_rerank'
    graph_enabled?: boolean
    court?: string | null
    decision_date_to?: string | null
    document_type?: string | null
    top_k?: number
  }) =>
    fetchJson<any>('/api/search/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  searchPetition: (params: { method: string; graph_enabled: boolean }) =>
    fetchJson<any>(`/api/search/petition?method=${encodeURIComponent(params.method)}&graph_enabled=${params.graph_enabled}`),

  // Review (Task 4)
  comparePayments: () => fetchJson<any>('/api/review/compare'),
  checkClaims: () => fetchJson<any>('/api/review/claims'),
  getMinutes: () => fetchJson<any>('/api/review/minutes'),
}
