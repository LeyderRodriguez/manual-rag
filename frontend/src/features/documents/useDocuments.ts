import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  listDocuments,
  listManufacturers,
  deleteDocument,
  ingest,
  type DocumentOut,
  type ManufacturerOut,
} from '@/lib/api'

export const DOCUMENTS_KEY = ['documents'] as const
export const MANUFACTURERS_KEY = ['manufacturers'] as const

export function useDocuments() {
  return useQuery<DocumentOut[]>({
    queryKey: DOCUMENTS_KEY,
    queryFn: listDocuments,
  })
}

export function useManufacturers() {
  return useQuery<ManufacturerOut[]>({
    queryKey: MANUFACTURERS_KEY,
    queryFn: listManufacturers,
  })
}

export function useDeleteDocument() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (docId: string) => deleteDocument(docId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: DOCUMENTS_KEY })
      qc.invalidateQueries({ queryKey: MANUFACTURERS_KEY })
    },
  })
}

export function useReSyncIndex() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => ingest(false),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: DOCUMENTS_KEY })
      qc.invalidateQueries({ queryKey: MANUFACTURERS_KEY })
    },
  })
}
