import { useMutation } from '@tanstack/react-query'
import { query, type QueryResponse } from '@/lib/api'

export function useQueryRag() {
  return useMutation<QueryResponse, Error, { question: string; manufacturer?: string }>({
    mutationFn: ({ question, manufacturer }) => query(question, manufacturer),
  })
}
