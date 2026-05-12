import { useState } from 'react'
import { useQueryRag } from '@/features/query/useQueryRag'
import { useManufacturers } from '@/features/documents/useDocuments'
import type { QueryResponse } from '@/lib/api'

export default function QueryPage() {
  const [question, setQuestion] = useState('')
  const [manufacturer, setManufacturer] = useState('')
  const [result, setResult] = useState<QueryResponse | null>(null)

  const { data: manufacturers } = useManufacturers()
  const ragMutation = useQueryRag()

  function handleSubmit() {
    if (!question.trim()) return
    ragMutation.mutate(
      { question, manufacturer: manufacturer || undefined },
      { onSuccess: (data) => setResult(data) },
    )
  }

  return (
    <div className="flex flex-col flex-1 px-8 pb-16">
      {/* Top bar */}
      <header className="flex justify-between items-center py-4 mb-6">
        <div>
          <h2 className="text-2xl font-black text-primary">Manual RAG</h2>
          <p className="text-sm text-on-surface-variant">Query your technical manuals</p>
        </div>
      </header>

      {/* Query form */}
      <section className="max-w-4xl mx-auto w-full mt-4">
        <div className="glass-card rounded-2xl p-5 flex flex-col gap-4">
          <div>
            <label htmlFor="system-query" className="text-xs tracking-widest uppercase font-bold text-primary mb-2 block">
              System Query
            </label>
            <textarea
              id="system-query"
              className="w-full bg-surface-container-lowest border border-outline-variant focus:border-primary rounded-xl p-4 text-on-surface text-base placeholder:text-on-surface-variant/40 outline-none transition-all resize-none"
              placeholder="Ask a technical question about the manuals..."
              rows={4}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) handleSubmit()
              }}
            />
          </div>
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <label htmlFor="manufacturer-filter" className="sr-only">Filter by manufacturer</label>
              <span className="material-symbols-outlined text-primary" aria-hidden="true">filter_list</span>
              <select
                id="manufacturer-filter"
                className="bg-surface-container-low border-none text-on-surface text-xs tracking-widest uppercase font-bold py-2 px-4 rounded-full outline-none cursor-pointer focus:ring-2 focus:ring-primary appearance-none"
                value={manufacturer}
                onChange={(e) => setManufacturer(e.target.value)}
              >
                <option value="">All Manufacturers</option>
                {manufacturers?.map((m) => (
                  <option key={m.manufacturer} value={m.manufacturer}>
                    {m.manufacturer}
                  </option>
                ))}
              </select>
            </div>
            <button
              onClick={handleSubmit}
              disabled={ragMutation.isPending || !question.trim()}
              className="flex items-center gap-2 px-8 py-3 bg-primary text-on-primary font-bold rounded-full hover:brightness-110 transition-all blue-glow disabled:opacity-40 disabled:cursor-not-allowed text-sm"
            >
              {ragMutation.isPending ? (
                <>
                  <span className="material-symbols-outlined animate-spin text-[18px]">progress_activity</span>
                  Querying...
                </>
              ) : (
                <>
                  Submit
                  <span className="material-symbols-outlined text-[18px]">send</span>
                </>
              )}
            </button>
          </div>
        </div>
      </section>

      {/* Response */}
      {result && (
        <section className="max-w-4xl mx-auto w-full mt-8 space-y-6">
          <div className="flex items-center gap-4">
            <div className="h-px flex-1 bg-outline-variant/50" />
            <span className="text-xs tracking-widest uppercase font-bold text-primary/60">Retrieval Results</span>
            <div className="h-px flex-1 bg-outline-variant/50" />
          </div>

          {/* Answer card */}
          <div className="glass-card rounded-2xl overflow-hidden">
            <div className="p-8 flex items-start gap-4">
              <div className="w-10 h-10 rounded-full bg-primary flex items-center justify-center text-on-primary shrink-0">
                <span className="material-symbols-outlined" style={{ fontVariationSettings: "'FILL' 1" }}>
                  auto_awesome
                </span>
              </div>
              <p className="text-base text-on-surface leading-relaxed whitespace-pre-wrap">{result.answer}</p>
            </div>

            {/* Sources */}
            {result.sources.length > 0 && (
              <div className="bg-surface-container-lowest/50 border-t border-outline-variant/30 p-6">
                <h4 className="text-xs tracking-widest uppercase font-bold text-primary mb-4 flex items-center gap-2">
                  <span className="material-symbols-outlined text-sm">book</span>
                  Referenced Sources
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {result.sources.map((src, i) => (
                    <div
                      key={i}
                      className="p-4 rounded-xl bg-surface-container-low border border-outline-variant/50 hover:border-primary/50 transition-colors cursor-default"
                    >
                      <div className="flex justify-between items-start mb-2">
                        <span className="text-xs tracking-widest uppercase font-bold text-primary truncate max-w-[70%]">
                          {src.doc_id}
                        </span>
                        <span className="bg-primary/20 text-primary text-[10px] px-2 py-0.5 rounded-full font-bold">
                          {(src.score * 100).toFixed(0)}%
                        </span>
                      </div>
                      <p className="text-xs tracking-widest uppercase text-on-surface-variant mt-2 opacity-60">
                        Page {src.page}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {ragMutation.isError && (
        <p className="max-w-4xl mx-auto w-full mt-6 text-error text-sm text-center">
          Error: {ragMutation.error.message}
        </p>
      )}
    </div>
  )
}
