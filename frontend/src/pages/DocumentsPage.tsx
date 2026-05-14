import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useDocuments, useDeleteDocument, useReSyncIndex } from '@/features/documents/useDocuments'
import type { DocumentOut } from '@/lib/api'

export default function DocumentsPage() {
  const navigate = useNavigate()
  const { data: documents, isLoading, isError } = useDocuments()
  const deleteMutation = useDeleteDocument()
  const resyncMutation = useReSyncIndex()

  const [search, setSearch] = useState('')
  const [pendingDelete, setPendingDelete] = useState<DocumentOut | null>(null)
  const [deleteError, setDeleteError] = useState('')
  const [resyncError, setResyncError] = useState('')

  const filtered = documents?.filter((d) =>
    [d.title, d.manufacturer, d.equipment_type].some((f) =>
      f.toLowerCase().includes(search.toLowerCase()),
    ),
  ) ?? []

  function confirmDelete() {
    if (!pendingDelete) return
    setDeleteError('')
    deleteMutation.mutate(pendingDelete.id, {
      onSuccess: () => setPendingDelete(null),
      onError: (err) => setDeleteError(err.message),
    })
  }

  return (
    <div className="flex flex-col flex-1 px-8 pb-16">
      {/* Top bar */}
      <header className="flex justify-between items-center py-4 mb-6">
        <div>
          <h2 className="text-2xl font-black text-primary">Technical Documents</h2>
          <p className="text-sm text-on-surface-variant">Manage and index your technical repository.</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => {
              setResyncError('')
              resyncMutation.mutate(undefined, {
                onError: (err) => setResyncError(err.message),
              })
            }}
            disabled={resyncMutation.isPending}
            className="border border-outline-variant text-on-surface-variant px-5 py-2.5 rounded-full font-bold flex items-center gap-2 hover:bg-surface-container-high transition-all text-sm disabled:opacity-40"
          >
            <span className="material-symbols-outlined text-[18px]">
              {resyncMutation.isPending ? 'progress_activity' : 'sync'}
            </span>
            {resyncMutation.isPending ? 'Syncing...' : 'Re-sync Index'}
          </button>
          {resyncError && (
            <p className="text-error text-xs text-center mt-2">{resyncError}</p>
          )}
          <button
            onClick={() => navigate('/documents/add')}
            className="bg-primary text-on-primary px-6 py-2.5 rounded-full font-bold flex items-center gap-2 blue-glow hover:brightness-110 transition-all text-sm"
          >
            <span className="material-symbols-outlined text-[18px]" style={{ fontVariationSettings: "'FILL' 1" }}>
              cloud_upload
            </span>
            Add Manual
          </button>
        </div>
      </header>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-4 mb-8">
        <div className="glass-card p-6 rounded-2xl flex items-center justify-between">
          <div>
            <p className="text-xs tracking-widest uppercase font-bold text-on-surface-variant mb-1">Total Indexed</p>
            <p className="text-2xl font-bold text-primary">
              {isLoading ? '—' : documents?.length ?? 0}
              <span className="text-base font-normal text-on-surface ml-2">Manuals</span>
            </p>
          </div>
          <div className="p-3 rounded-full bg-primary/10 border border-primary/20">
            <span className="material-symbols-outlined text-primary">folder_open</span>
          </div>
        </div>
        <div className="glass-card p-6 rounded-2xl flex items-center justify-between">
          <div>
            <p className="text-xs tracking-widest uppercase font-bold text-on-surface-variant mb-1">Manufacturers</p>
            <p className="text-2xl font-bold text-primary">
              {isLoading ? '—' : new Set(documents?.map((d) => d.manufacturer)).size}
              <span className="text-base font-normal text-on-surface ml-2">Brands</span>
            </p>
          </div>
          <div className="p-3 rounded-full bg-secondary-container/20 border border-secondary/20">
            <span className="material-symbols-outlined text-secondary">factory</span>
          </div>
        </div>
        <div className="glass-card p-6 rounded-2xl flex items-center justify-between">
          <div>
            <p className="text-xs tracking-widest uppercase font-bold text-on-surface-variant mb-1">Equipment Types</p>
            <p className="text-2xl font-bold text-primary">
              {isLoading ? '—' : new Set(documents?.map((d) => d.equipment_type)).size}
              <span className="text-base font-normal text-on-surface ml-2">Types</span>
            </p>
          </div>
          <div className="p-3 rounded-full bg-primary/10 border border-primary/20">
            <span className="material-symbols-outlined text-primary">category</span>
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="glass-card rounded-2xl overflow-hidden border border-outline-variant/30">
        {/* Table header */}
        <div className="px-6 py-4 border-b border-outline-variant bg-surface-container-low/50 flex justify-between items-center">
          <div className="relative">
            <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant text-[20px]">
              search
            </span>
            <input
              className="bg-surface-dim border border-outline-variant rounded-full pl-10 pr-4 py-2 text-sm text-on-surface focus:border-primary outline-none w-64 transition-all"
              placeholder="Filter documents..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </div>

        {isLoading && (
          <div className="py-16 text-center text-on-surface-variant">
            <span className="material-symbols-outlined animate-spin text-primary text-4xl">progress_activity</span>
          </div>
        )}

        {isError && (
          <div className="py-16 text-center text-error text-sm space-y-4">
            <p>Failed to load documents.</p>
            <button
              onClick={() => window.location.reload()}
              className="px-6 py-2 rounded-full bg-primary text-on-primary font-bold text-sm"
            >
              Retry
            </button>
          </div>
        )}

        {!isLoading && !isError && (
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="bg-surface-container-highest/30">
                  {['Title', 'Manufacturer', 'Equipment Type', 'Language', 'Description', ''].map((h) => (
                    <th key={h} className="px-6 py-4 text-xs tracking-widest uppercase font-bold text-primary border-b border-outline-variant">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/20">
                {filtered.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-6 py-12 text-center text-on-surface-variant text-sm">
                      No documents found.
                    </td>
                  </tr>
                ) : (
                  filtered.map((doc) => (
                    <tr key={doc.id} className="hover:bg-primary/5 transition-colors">
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <span className="material-symbols-outlined text-primary text-[20px]">description</span>
                          <span className="text-sm font-medium text-on-surface">{doc.title}</span>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-sm text-on-surface-variant">{doc.manufacturer}</td>
                      <td className="px-6 py-4">
                        <span className="bg-primary/10 px-3 py-1 rounded-full text-[11px] font-bold border border-primary/20 text-primary">
                          {doc.equipment_type}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-sm text-on-surface-variant">{doc.language}</td>
                      <td className="px-6 py-4 text-sm text-on-surface-variant max-w-xs truncate">{doc.description}</td>
                      <td className="px-6 py-4 text-right">
                        <button
                          onClick={() => { setPendingDelete(doc); setDeleteError('') }}
                          className="p-2 text-error/60 hover:text-error transition-all hover:scale-110"
                        >
                          <span className="material-symbols-outlined" style={{ fontVariationSettings: "'FILL' 1" }}>
                            delete
                          </span>
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Delete confirmation dialog */}
      {pendingDelete && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-dialog-title"
          onKeyDown={(e) => { if (e.key === 'Escape') setPendingDelete(null) }}
        >
          <div className="glass-surface p-8 rounded-2xl max-w-md w-full mx-4">
            <h3 id="delete-dialog-title" className="sr-only">Confirm Deletion</h3>
            <div className="flex items-center gap-4 mb-6">
              <div className="w-12 h-12 rounded-full bg-error/10 flex items-center justify-center text-error border border-error/20">
                <span className="material-symbols-outlined text-[28px]">warning</span>
              </div>
              <h3 className="text-xl font-bold text-on-surface">Confirm Deletion</h3>
            </div>
            <p className="text-sm text-on-surface-variant mb-8 leading-relaxed">
              Are you sure you want to permanently delete{' '}
              <span className="text-on-surface font-bold italic">{pendingDelete.title}</span>?
              This action cannot be undone.
            </p>
            {deleteError && (
              <p className="text-error text-sm mb-4 text-center">{deleteError}</p>
            )}
            <div className="flex gap-4 justify-end">
              <button
                onClick={() => { setPendingDelete(null); setDeleteError('') }}
                className="px-6 py-2.5 rounded-full text-on-surface-variant font-bold hover:bg-surface-variant/20 transition-all text-sm"
              >
                Cancel
              </button>
              <button
                onClick={confirmDelete}
                disabled={deleteMutation.isPending}
                className="px-6 py-2.5 rounded-full bg-error text-on-error font-bold hover:brightness-110 transition-all disabled:opacity-50 text-sm"
              >
                {deleteMutation.isPending ? 'Deleting...' : 'Delete Forever'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
