import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120_000,
})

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
  const { data } = await api.post<QueryResponse>('/query', {
    question,
    manufacturer: manufacturer || null,
  })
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
  const { data } = await api.post<ConfirmResponse>('/documents/confirm', payload)
  return data
}

export async function deleteDocument(docId: string) {
  const { data } = await api.delete<DeleteResponse>(`/documents/${docId}`)
  return data
}

export async function ingest(reset = false) {
  const { data } = await api.post<IngestResponse>('/ingest', { reset })
  return data
}

export async function healthCheck() {
  const { data } = await api.get<{ status: string }>('/health')
  return data
}

export default api
