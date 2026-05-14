import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { useQueryRag } from '@/features/query/useQueryRag'
import { useManufacturers } from '@/features/documents/useDocuments'
import type { QueryResponse, SourceOut } from '@/lib/api'

type ConfidenceLevel = 'high' | 'medium' | 'low'

function getConfidence(sources: SourceOut[]): ConfidenceLevel {
  if (sources.length === 0) return 'low'
  const strongSources = sources.filter(s => s.score > 2.0).length
  if (strongSources >= 2) return 'high'
  if (strongSources >= 1) return 'medium'
  return 'low'
}

const CONFIDENCE_CONFIG: Record<ConfidenceLevel, { label: string; classes: string; icon: string }> = {
  high:   { label: 'High confidence',   classes: 'bg-green-500/10 text-green-400 border-green-500/20',  icon: 'verified' },
  medium: { label: 'Medium confidence', classes: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20', icon: 'info' },
  low:    { label: 'Low confidence',    classes: 'bg-red-500/10 text-red-400 border-red-500/20',         icon: 'warning' },
}
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/components/ui/tooltip'
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '@/components/ui/popover'
import { Button } from '@/components/ui/button'

export default function QueryPage() {
  const [question, setQuestion] = useState('')
  const [manufacturer, setManufacturer] = useState('')
  const [result, setResult] = useState<QueryResponse | null>(null)
  const [selectOpen, setSelectOpen] = useState(false)

  const { data: manufacturers, isLoading: manufacturersLoading } = useManufacturers()
  const ragMutation = useQueryRag()

  function handleSubmit() {
    if (!question.trim() || ragMutation.isPending) return
    setResult(null)
    ragMutation.mutate(
      { question, manufacturer: manufacturer || undefined },
      { onSuccess: (data) => setResult(data) },
    )
  }

  return (
    <div className="flex flex-col flex-1 min-h-screen">
      {/* Main content: welcome or results */}
      <div className="flex-1 flex flex-col items-center justify-center px-8 pb-4 overflow-y-auto scrollbar-thin">
        {ragMutation.isError && (
          <p className="text-error text-sm text-center mb-4">
            Error: {ragMutation.error.message}
          </p>
        )}
        {!result ? (
          <div className="max-w-xl w-full text-center space-y-6">
            <div className="inline-flex items-center justify-center w-14 h-14 rounded-full bg-primary/10">
              <span className="material-symbols-outlined text-2xl text-primary" style={{ fontVariationSettings: "'FILL' 1" }}>
                auto_awesome
              </span>
            </div>
            <div>
              <h2 className="text-3xl font-bold text-on-surface">How can TechRAG help you today?</h2>
              <p className="text-sm text-on-surface-variant mt-2 max-w-md mx-auto">
                Ask technical questions about your manuals — temperature limits, wiring specs, maintenance procedures, and more.
              </p>
            </div>
          </div>
        ) : (
          <div className="max-w-4xl w-full space-y-6 py-6">
            {/* Answer card */}
            <div className="card-surface rounded-2xl overflow-hidden">
              <div className="p-6 flex items-start gap-4">
                <div className="w-9 h-9 rounded-full bg-primary flex items-center justify-center text-on-primary shrink-0 mt-0.5">
                  <span className="material-symbols-outlined text-sm" style={{ fontVariationSettings: "'FILL' 1" }}>
                    auto_awesome
                  </span>
                </div>
                <div className="flex-1 min-w-0">
                  <div className="text-sm text-on-surface leading-relaxed prose prose-invert max-w-none">
                    <ReactMarkdown>{result.answer}</ReactMarkdown>
                  </div>
                  {(() => {
                    const level = getConfidence(result.sources)
                    const cfg = CONFIDENCE_CONFIG[level]
                    return (
                      <div className={`inline-flex items-center gap-1.5 mt-3 px-2.5 py-1 rounded-full border text-[11px] font-bold tracking-widest uppercase ${cfg.classes}`}>
                        <span className="material-symbols-outlined text-sm" style={{ fontVariationSettings: "'FILL' 1" }}>{cfg.icon}</span>
                        {cfg.label}
                      </div>
                    )
                  })()}
                </div>
              </div>

              {/* Sources */}
              {result.sources.length > 0 && (
                <div className="border-t border-outline-variant/30 p-5">
                  <h4 className="text-xs tracking-widest uppercase font-bold text-on-surface-variant mb-3 flex items-center gap-2">
                    <span className="material-symbols-outlined text-sm">book</span>
                    Referenced Sources
                  </h4>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    {result.sources.map((src, idx) => (
                      <div
                        key={src.doc_id}
                        className="p-3 rounded-xl bg-surface-container-low border border-outline-variant/30"
                      >
                        <div className="flex justify-between items-start mb-1">
                          <Tooltip>
                            <TooltipTrigger asChild>
                              <span className="text-xs tracking-widest uppercase font-bold text-primary truncate max-w-[70%] cursor-help">
                                {src.doc_id}
                              </span>
                            </TooltipTrigger>
                            <TooltipContent className="bg-surface-container-high text-on-surface text-xs border border-outline-variant/30">
                              <p className="break-all">{src.doc_id}</p>
                              <p className="text-on-surface-variant mt-1">Page {src.page}</p>
                            </TooltipContent>
                          </Tooltip>
                          <span className="bg-primary/10 text-primary text-[10px] px-2 py-0.5 rounded-full font-bold">
                            #{idx + 1}
                          </span>
                        </div>
                        <p className="text-xs tracking-widest uppercase text-on-surface-variant mt-1 opacity-60">
                          Page {src.page}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Bottom input bar */}
      <div className="px-8 pb-6 pt-2">
        <div className="max-w-4xl mx-auto">
          <div className="input-bar rounded-2xl p-3 transition-colors">
            <label htmlFor="system-query" className="sr-only">Ask a technical question</label>
            <textarea
              id="system-query"
              className="w-full bg-transparent border-none text-sm text-on-surface placeholder:text-on-surface-variant/50 outline-none resize-none min-h-[24px] max-h-[200px] leading-relaxed"
              placeholder="Ask a technical question..."
              rows={1}
              value={question}
              onChange={(e) => {
                setQuestion(e.target.value)
                e.target.style.height = 'auto'
                e.target.style.height = e.target.scrollHeight + 'px'
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) handleSubmit()
              }}
            />
            <div className="flex items-center justify-between mt-3 pt-2 border-t border-outline-variant/20">
              <Popover open={selectOpen} onOpenChange={setSelectOpen}>
                  <PopoverTrigger asChild>
                    <Button
                      variant="ghost"
                      role="combobox"
                      aria-expanded={selectOpen}
                      className="text-xs tracking-widest uppercase font-bold text-on-surface-variant hover:text-on-surface px-3 py-1.5 rounded-full h-auto border border-outline-variant/30 bg-surface-container-low hover:bg-surface-container"
                    >
                      <span className="material-symbols-outlined text-sm mr-1">filter_list</span>
                      {manufacturer || 'All Manufacturers'}
                      <span className="material-symbols-outlined text-sm ml-1">
                        {selectOpen ? 'expand_less' : 'expand_more'}
                      </span>
                    </Button>
                  </PopoverTrigger>
                  <PopoverContent className="w-72 p-0 rounded-lg bg-surface-container border border-outline-variant/30 shadow-lg overflow-hidden" align="end">
                    {/* Header */}
                    <div className="flex items-center justify-between px-4 py-3 border-b border-outline-variant/30">
                      <span className="text-[11px] tracking-widest uppercase font-bold text-on-surface-variant">
                        Current Knowledge Base
                      </span>
                      <span
                        className="material-symbols-outlined text-sm text-on-surface-variant cursor-pointer hover:text-on-surface transition-colors"
                        onClick={() => setSelectOpen(false)}
                      >
                        close
                      </span>
                    </div>

                    {/* Items */}
                    <div className="p-1.5">
                      {manufacturers?.map((m) => {
                        const isActive = manufacturer === m.manufacturer
                        return (
                          <div
                            key={m.manufacturer}
                            onClick={() => {
                              setManufacturer(m.manufacturer)
                              setSelectOpen(false)
                            }}
                            className={`flex items-center justify-between px-3 py-2.5 rounded-lg cursor-pointer transition-all group ${
                              isActive
                                ? 'bg-surface-container-low'
                                : 'hover:bg-surface-container-low/50'
                            }`}
                          >
                            <div className="flex flex-col min-w-0">
                              <span className={`text-xs tracking-widest uppercase font-bold ${
                                isActive ? 'text-primary' : 'text-on-surface'
                              }`}>
                                {m.manufacturer}
                              </span>
                              <span className="text-[11px] text-on-surface-variant truncate mt-0.5">
                                {m.equipment_types.join(', ')}
                              </span>
                            </div>
                            <span className={`material-symbols-outlined text-sm shrink-0 ml-3 transition-all ${
                              isActive
                                ? 'text-primary opacity-100'
                                : 'text-primary opacity-0 group-hover:opacity-100'
                            }`}>
                              check_circle
                            </span>
                          </div>
                        )
                      })}
                      {manufacturersLoading ? (
                        <div className="text-center py-6 text-xs text-on-surface-variant">
                          Loading...
                        </div>
                      ) : !manufacturers || manufacturers.length === 0 ? (
                        <div className="text-center py-6 text-xs text-on-surface-variant">
                          No manufacturers found
                        </div>
                      ) : null}
                    </div>

                    {/* All Manufacturers option */}
                    <div
                      onClick={() => {
                        setManufacturer('')
                        setSelectOpen(false)
                      }}
                      className={`flex items-center justify-between px-4 py-3 border-t border-outline-variant/30 cursor-pointer transition-colors hover:bg-surface-container-low/50 ${
                        !manufacturer ? 'bg-surface-container-low' : ''
                      }`}
                    >
                      <span className="text-xs tracking-widest uppercase font-bold text-on-surface-variant hover:text-on-surface transition-colors">
                        All Manufacturers
                      </span>
                      <span className="material-symbols-outlined text-sm text-on-surface-variant">chevron_right</span>
                    </div>
                  </PopoverContent>
                </Popover>
              <button
                onClick={handleSubmit}
                disabled={ragMutation.isPending || !question.trim()}
                className="w-9 h-9 rounded-full bg-primary text-on-primary flex items-center justify-center hover:brightness-110 transition-all disabled:opacity-40 disabled:cursor-not-allowed active:scale-[0.95]"
              >
                {ragMutation.isPending ? (
                  <span className="material-symbols-outlined text-sm animate-spin">progress_activity</span>
                ) : (
                  <span className="material-symbols-outlined text-sm">arrow_upward</span>
                )}
              </button>
            </div>
          </div>
          <p className="mt-2 text-center text-[11px] text-on-surface-variant/40">
            TechRAG may produce inaccurate information. Verify against official manuals.
          </p>
        </div>
      </div>
    </div>
  )
}
