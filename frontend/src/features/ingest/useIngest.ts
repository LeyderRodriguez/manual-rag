import { useMutation, useQueryClient } from '@tanstack/react-query'
import { inferMetadata, confirmDocument, type InferResponse, type ConfirmResponse } from '@/lib/api'
import { DOCUMENTS_KEY, MANUFACTURERS_KEY } from '@/features/documents/useDocuments'

export function useInferMetadata() {
  return useMutation<InferResponse, Error, File>({
    mutationFn: (file) => inferMetadata(file),
  })
}

export function useConfirmDocument() {
  const qc = useQueryClient()
  return useMutation<
    ConfirmResponse,
    Error,
    { temp_id: string; manufacturer: string; equipment_type: string; language: string; title: string; description: string }
  >({
    mutationFn: confirmDocument,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: DOCUMENTS_KEY })
      qc.invalidateQueries({ queryKey: MANUFACTURERS_KEY })
    },
  })
}
