import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 30_000,
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const detail = error.response?.data?.detail
    if (detail) {
      const message = Array.isArray(detail)
        ? detail.map((e: { msg: string }) => e.msg).join('; ')
        : detail
      return Promise.reject(new Error(message))
    }
    return Promise.reject(error)
  },
)

export interface SourceOut {
  doc_id: string
  page: string
  score: number
}

export interface QueryResponse {
  answer: string
  sources: SourceOut[]
}

export interface DocumentOut {
  id: string
  title: string
  manufacturer: string
  equipment_type: string
  language: string
  description: string
}

export interface ManufacturerOut {
  manufacturer: string
  equipment_types: string[]
  count: number
}

export interface InferResponse {
  temp_id: string
  manufacturer: string
  equipment_type: string
  language: string
  title: string
  description: string
}

export interface ConfirmResponse {
  document_count: number
  total_chunks: number
}

export interface DeleteResponse {
  deleted_id: string
  document_count: number
  total_chunks: number
}

export interface IngestResponse {
  document_count: number
  total_chunks: number
}

export async function query(question: string, manufacturer?: string) {
  const { data } = await api.post<QueryResponse>(
    '/query',
    { question, manufacturer: manufacturer || null },
    { timeout: 120_000 },
  )
  return data
}

export async function listDocuments() {
  const { data } = await api.get<DocumentOut[]>('/documents')
  return data
}

export async function listManufacturers() {
  const { data } = await api.get<ManufacturerOut[]>('/documents/manufacturers')
  return data
}

export async function inferMetadata(file: File) {
  const form = new FormData()
  form.append('file', file)
  const { data } = await api.post<InferResponse>('/documents/infer', form)
  return data
}

export async function confirmDocument(payload: {
  temp_id: string
  manufacturer: string
  equipment_type: string
  language: string
  title: string
  description: string
}) {
  const { data } = await api.post<ConfirmResponse>(
    '/documents/confirm',
    payload,
    { timeout: 120_000 },
  )
  return data
}

export async function deleteDocument(docId: string) {
  const { data } = await api.delete<DeleteResponse>(`/documents/${docId}`)
  return data
}

export async function ingest(reset = false) {
  const { data } = await api.post<IngestResponse>(
    '/ingest',
    { reset },
    { timeout: 300_000 },
  )
  return data
}

export async function healthCheck() {
  const { data } = await api.get<{ status: string }>('/health')
  return data
}

export default api
