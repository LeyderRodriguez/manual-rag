import { useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useInferMetadata, useConfirmDocument } from '@/features/ingest/useIngest'
import type { InferResponse } from '@/lib/api'

type Step = 1 | 2 | 3

interface Metadata {
  temp_id: string
  manufacturer: string
  equipment_type: string
  language: string
  title: string
  description: string
}

function StepIndicator({ current }: { current: Step }) {
  const steps = [
    { n: 1, label: 'Upload' },
    { n: 2, label: 'Details' },
    { n: 3, label: 'Confirm' },
  ] as const

  return (
    <div className="flex items-center justify-center gap-4 mb-12">
      {steps.map((s, i) => (
        <div key={s.n} className="flex items-center gap-4">
          <div className="flex flex-col items-center gap-2">
            <div
              className={`w-10 h-10 rounded-full font-bold flex items-center justify-center transition-all ${
                current >= s.n
                  ? 'bg-primary-container text-on-primary blue-glow ring-4 ring-primary-container/20'
                  : 'bg-surface-container-highest text-on-surface-variant opacity-40'
              }`}
            >
              {current > s.n ? (
                <span className="material-symbols-outlined text-[18px]" style={{ fontVariationSettings: "'FILL' 1" }}>
                  check
                </span>
              ) : (
                s.n
              )}
            </div>
            <span
              className={`text-[10px] tracking-widest uppercase font-bold ${
                current >= s.n ? 'text-primary-container' : 'text-on-surface-variant opacity-40'
              }`}
            >
              {s.label}
            </span>
          </div>
          {i < steps.length - 1 && (
            <div className={`w-16 h-0.5 mb-6 ${current > s.n ? 'bg-primary-container' : 'bg-outline-variant'}`} />
          )}
        </div>
      ))}
    </div>
  )
}

export default function AddManualPage() {
  const navigate = useNavigate()
  const [step, setStep] = useState<Step>(1)
  const [file, setFile] = useState<File | null>(null)
  const [metadata, setMetadata] = useState<Metadata | null>(null)
  const [isDragging, setIsDragging] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const inferMutation = useInferMetadata()
  const confirmMutation = useConfirmDocument()

  function handleFile(f: File) {
    if (!f.name.toLowerCase().endsWith('.pdf')) {
      alert('Only PDF files are supported. Please select a .pdf file.')
      return
    }
    setFile(f)
  }

  function handleDrop(e: React.DragEvent) {
    e.preventDefault()
    setIsDragging(false)
    const f = e.dataTransfer.files[0]
    if (f) handleFile(f)
  }

  async function handleNext() {
    if (step === 1 && file) {
      inferMutation.mutate(file, {
        onSuccess: (data: InferResponse) => {
          setMetadata({
            temp_id: data.temp_id,
            manufacturer: data.manufacturer,
            equipment_type: data.equipment_type,
            language: data.language,
            title: data.title,
            description: data.description,
          })
          setStep(2)
        },
      })
    } else if (step === 2) {
      setStep(3)
    }
  }

  function handleConfirm() {
    if (!metadata) return
    confirmMutation.mutate(metadata, {
      onSuccess: () => navigate('/documents'),
    })
  }

  return (
    <div className="flex flex-col flex-1 px-8 pb-16">
      <header className="flex justify-between items-center py-4 mb-6">
        <div>
          <h2 className="text-2xl font-black text-primary">Add Manual</h2>
          <p className="text-sm text-on-surface-variant">Ingest a new technical document</p>
        </div>
      </header>

      <section className="flex flex-1 items-start justify-center">
        <div className="glass-surface w-full max-w-4xl rounded-2xl p-10 flex flex-col relative overflow-hidden shadow-2xl">
          {/* Ambient lights */}
          <div className="absolute -top-24 -right-24 w-64 h-64 bg-primary-container/10 blur-[80px] rounded-full pointer-events-none" />
          <div className="absolute -bottom-24 -left-24 w-64 h-64 bg-primary-container/5 blur-[80px] rounded-full pointer-events-none" />

          <StepIndicator current={step} />

          {/* Step 1: Upload */}
          {step === 1 && (
            <div className="flex flex-col flex-1">
              <div className="mb-6 text-center">
                <h3 className="text-xl font-bold text-primary">Ingest Technical Document</h3>
                <p className="text-sm text-on-surface-variant mt-1">Upload your PDF for AI processing and semantic indexing.</p>
              </div>
              <div
                onDragOver={(e) => { e.preventDefault(); setIsDragging(true) }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`flex-1 min-h-64 border-2 border-dashed rounded-2xl flex flex-col items-center justify-center gap-6 cursor-pointer transition-all ${
                  isDragging
                    ? 'border-primary-container bg-primary-container/10'
                    : file
                    ? 'border-primary-container/50 bg-primary-container/5'
                    : 'border-outline-variant hover:border-primary-container/50 hover:bg-primary-container/5'
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf"
                  className="hidden"
                  onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])}
                />
                <div className="w-20 h-20 rounded-full bg-surface-container flex items-center justify-center">
                  <span className="material-symbols-outlined text-[48px] text-primary-container">
                    {file ? 'task' : 'cloud_upload'}
                  </span>
                </div>
                {file ? (
                  <div className="text-center">
                    <p className="text-base font-semibold text-on-surface">{file.name}</p>
                    <p className="text-sm text-on-surface-variant">{(file.size / 1024 / 1024).toFixed(2)} MB · Ready to process</p>
                  </div>
                ) : (
                  <div className="text-center">
                    <p className="text-base font-semibold text-on-surface">Drag and drop your technical manual</p>
                    <p className="text-sm text-on-surface-variant">Supports PDF up to 100MB</p>
                  </div>
                )}
                {!file && (
                  <span className="px-6 py-2 bg-surface-container-high border border-outline-variant rounded-full text-xs tracking-widest uppercase font-bold hover:bg-surface-bright transition-colors">
                    Browse Files
                  </span>
                )}
              </div>
            </div>
          )}

          {/* Step 2: Metadata */}
          {step === 2 && metadata && (
            <div className="flex flex-col">
              <div className="mb-6">
                <h3 className="text-xl font-bold text-primary">Metadata Configuration</h3>
                <p className="text-sm text-on-surface-variant mt-1">Review and edit the AI-inferred metadata.</p>
              </div>
              <div className="grid grid-cols-2 gap-4">
                {(
                  [
                    { key: 'manufacturer', label: 'Manufacturer' },
                    { key: 'equipment_type', label: 'Equipment Type' },
                    { key: 'language', label: 'Language' },
                    { key: 'title', label: 'Manual Title' },
                  ] as const
                ).map(({ key, label }) => (
                  <div key={key} className="flex flex-col gap-2">
                    <label className="text-xs tracking-widest uppercase font-bold text-primary-container">{label}</label>
                    <input
                      className="bg-surface-container-low border border-outline-variant focus:border-primary-container focus:ring-1 focus:ring-primary-container rounded-xl px-4 py-3 text-on-surface text-sm outline-none transition-all"
                      value={metadata[key]}
                      onChange={(e) => setMetadata({ ...metadata, [key]: e.target.value })}
                    />
                  </div>
                ))}
                <div className="flex flex-col gap-2 col-span-2">
                  <label className="text-xs tracking-widest uppercase font-bold text-primary-container">Technical Description</label>
                  <textarea
                    className="bg-surface-container-low border border-outline-variant focus:border-primary-container focus:ring-1 focus:ring-primary-container rounded-xl px-4 py-3 text-on-surface text-sm outline-none transition-all resize-none"
                    rows={4}
                    value={metadata.description}
                    onChange={(e) => setMetadata({ ...metadata, description: e.target.value })}
                  />
                </div>
              </div>
            </div>
          )}

          {/* Step 3: Confirm */}
          {step === 3 && metadata && (
            <div className="flex flex-col">
              <div className="mb-6">
                <h3 className="text-xl font-bold text-primary">Confirm Ingestion</h3>
                <p className="text-sm text-on-surface-variant mt-1">Review the final document details before indexing.</p>
              </div>
              <div className="glass-card rounded-2xl p-6 space-y-4">
                {[
                  { label: 'Title', value: metadata.title },
                  { label: 'Manufacturer', value: metadata.manufacturer },
                  { label: 'Equipment Type', value: metadata.equipment_type },
                  { label: 'Language', value: metadata.language },
                  { label: 'Description', value: metadata.description },
                ].map(({ label, value }) => (
                  <div key={label} className="flex gap-4">
                    <span className="text-xs tracking-widest uppercase font-bold text-primary-container w-36 shrink-0 pt-0.5">
                      {label}
                    </span>
                    <span className="text-sm text-on-surface">{value}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Navigation */}
          <div className="mt-10 flex justify-between items-center border-t border-outline-variant/30 pt-6">
            <button
              onClick={() => {
                if (confirmMutation.isError) { setStep(1); setMetadata(null); confirmMutation.reset() }
                else if (step > 1) setStep((s) => (s - 1) as Step)
                else navigate('/documents')
              }}
              className="flex items-center gap-2 px-6 py-3 text-xs tracking-widest uppercase font-bold text-on-surface-variant hover:text-on-surface transition-colors"
            >
              <span className="material-symbols-outlined">arrow_back</span>
              Back
            </button>

            {step < 3 ? (
              <button
                onClick={handleNext}
                disabled={
                  (step === 1 && (!file || inferMutation.isPending)) ||
                  (step === 2 && !metadata)
                }
                className="flex items-center gap-2 px-10 py-3 bg-primary-container text-on-primary font-bold rounded-full blue-glow hover:brightness-110 active:scale-95 transition-all text-xs tracking-widest uppercase disabled:opacity-40 disabled:cursor-not-allowed"
              >
                {inferMutation.isPending ? 'Analyzing...' : 'Next Step'}
                {!inferMutation.isPending && <span className="material-symbols-outlined">arrow_forward</span>}
              </button>
            ) : (
              <button
                onClick={handleConfirm}
                disabled={confirmMutation.isPending}
                className="flex items-center gap-2 px-10 py-3 bg-primary text-on-primary font-bold rounded-full blue-glow hover:brightness-110 active:scale-95 transition-all text-xs tracking-widest uppercase disabled:opacity-40 disabled:cursor-not-allowed"
              >
                {confirmMutation.isPending ? 'Indexing...' : 'Index Document'}
                {!confirmMutation.isPending && (
                  <span className="material-symbols-outlined" style={{ fontVariationSettings: "'FILL' 1" }}>
                    check_circle
                  </span>
                )}
              </button>
            )}
          </div>

          {(inferMutation.isError || confirmMutation.isError) && (
            <div className="mt-4 text-center space-y-3">
              <p className="text-error text-sm">
                {(inferMutation.error ?? confirmMutation.error)?.message || 'An unexpected error occurred.'}
              </p>
              {confirmMutation.isError && (
                <button
                  onClick={() => { setStep(1); setMetadata(null); confirmMutation.reset() }}
                  className="px-6 py-2 rounded-full bg-surface-container-high border border-outline-variant text-xs tracking-widest uppercase font-bold hover:bg-surface-bright transition-colors"
                >
                  Start Over — Upload Again
                </button>
              )}
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
