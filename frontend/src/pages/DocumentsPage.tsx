import { useState, useEffect, useCallback } from 'react'
import { listDocuments, listTags, deleteDocument, setDocumentTags, suggestTags, reindexDocument, previewUrl, downloadUrl } from '../api'
import type { Document, Tag } from '../types'

function formatBytes(b: number) {
  if (b < 1024) return b + ' B'
  if (b < 1024 * 1024) return (b / 1024).toFixed(1) + ' KB'
  return (b / 1024 / 1024).toFixed(1) + ' MB'
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    ready: 'bg-green-100 text-green-700',
    processing: 'bg-yellow-100 text-yellow-700',
    uploaded: 'bg-blue-100 text-blue-700',
    error: 'bg-red-100 text-red-700',
  }
  return (
    <span className={`inline-block text-xs px-2 py-0.5 rounded-full font-medium ${colors[status] || 'bg-gray-100 text-gray-600'}`}>
      {status}
    </span>
  )
}

function TagPill({ name, color }: { name: string; color?: string | null }) {
  return (
    <span
      className="inline-block text-xs px-2 py-0.5 rounded-full border font-medium"
      style={color ? { borderColor: color, color } : undefined}
    >
      {name}
    </span>
  )
}

interface TagDialogProps {
  doc: Document
  tags: Tag[]
  onClose: () => void
  onSaved: () => void
}

function TagDialog({ doc, tags, onClose, onSaved }: TagDialogProps) {
  const [t1, setT1] = useState(doc.tags.find(t => t.slot === 1)?.id.toString() || '')
  const [t2, setT2] = useState(doc.tags.find(t => t.slot === 2)?.id.toString() || '')
  const [suggesting, setSuggesting] = useState(false)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const suggest = async () => {
    setSuggesting(true)
    setError('')
    try {
      const s = await suggestTags(doc.id)
      setT1(String(s.tag1_id))
      setT2(String(s.tag2_id))
    } catch (e: any) {
      setError(e.message)
    } finally {
      setSuggesting(false)
    }
  }

  const save = async () => {
    if (!t1 || !t2) { setError('Beide Tags müssen gesetzt sein.'); return }
    if (t1 === t2) { setError('Tag 1 und Tag 2 müssen verschieden sein.'); return }
    setSaving(true)
    try {
      await setDocumentTags(doc.id, Number(t1), Number(t2))
      onSaved()
      onClose()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50" onClick={onClose}>
      <div className="bg-white rounded-xl shadow-xl p-6 w-full max-w-sm" onClick={e => e.stopPropagation()}>
        <h3 className="font-semibold text-gray-900 mb-1">Tags setzen</h3>
        <p className="text-xs text-gray-500 mb-4">{doc.original_filename}</p>

        <div className="space-y-3 mb-4">
          <div>
            <label className="text-xs font-medium text-gray-600 block mb-1">Tag Slot 1 (Hauptkategorie)</label>
            <select value={t1} onChange={e => setT1(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
              <option value="">— wählen —</option>
              {tags.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-gray-600 block mb-1">Tag Slot 2 (Unterkategorie)</label>
            <select value={t2} onChange={e => setT2(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
              <option value="">— wählen —</option>
              {tags.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
        </div>

        {error && <p className="text-xs text-red-600 mb-3">{error}</p>}

        <div className="flex gap-2">
          <button onClick={suggest} disabled={suggesting}
            className="flex-1 border border-blue-300 text-blue-600 hover:bg-blue-50 text-sm py-1.5 rounded-lg transition-colors disabled:opacity-50">
            {suggesting ? 'KI denkt…' : '✨ KI-Vorschlag'}
          </button>
          <button onClick={save} disabled={saving}
            className="flex-1 bg-blue-600 hover:bg-blue-700 text-white text-sm py-1.5 rounded-lg transition-colors disabled:opacity-50">
            {saving ? 'Speichern…' : 'Speichern'}
          </button>
        </div>
      </div>
    </div>
  )
}

export default function DocumentsPage() {
  const [docs, setDocs] = useState<Document[]>([])
  const [tags, setTags] = useState<Tag[]>([])
  const [filter1, setFilter1] = useState('')
  const [filter2, setFilter2] = useState('')
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(false)
  const [tagDoc, setTagDoc] = useState<Document | null>(null)
  const [previewDoc, setPreviewDoc] = useState<Document | null>(null)
  const LIMIT = 20

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [d, t] = await Promise.all([
        listDocuments({ tag1: filter1 || undefined, tag2: filter2 || undefined, limit: LIMIT, offset }),
        listTags(),
      ])
      setDocs(d)
      setTags(t)
    } finally {
      setLoading(false)
    }
  }, [filter1, filter2, offset])

  useEffect(() => { load() }, [load])

  const handleDelete = async (id: number) => {
    if (!confirm('Dokument löschen?')) return
    await deleteDocument(id)
    load()
  }

  const handleReindex = async (id: number) => {
    await reindexDocument(id)
    setTimeout(load, 1000)
  }

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-xl font-semibold text-gray-900">Dokumente</h2>
        <a href="/upload" className="bg-blue-600 hover:bg-blue-700 text-white text-sm px-4 py-2 rounded-lg transition-colors">
          + Hochladen
        </a>
      </div>

      {/* Filter */}
      <div className="flex gap-3 mb-4">
        <select value={filter1} onChange={e => { setFilter1(e.target.value); setOffset(0) }}
          className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
          <option value="">Alle Tag-1</option>
          {tags.map(t => <option key={t.id} value={t.name}>{t.name}</option>)}
        </select>
        <select value={filter2} onChange={e => { setFilter2(e.target.value); setOffset(0) }}
          className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
          <option value="">Alle Tag-2</option>
          {tags.map(t => <option key={t.id} value={t.name}>{t.name}</option>)}
        </select>
        {(filter1 || filter2) && (
          <button onClick={() => { setFilter1(''); setFilter2(''); setOffset(0) }}
            className="text-sm text-gray-500 hover:text-gray-700">✕ Filter</button>
        )}
      </div>

      {/* Liste */}
      {loading ? (
        <div className="text-center py-12 text-gray-400">Laden…</div>
      ) : docs.length === 0 ? (
        <div className="text-center py-12 text-gray-400">Keine Dokumente gefunden.</div>
      ) : (
        <div className="space-y-2">
          {docs.map(doc => (
            <div key={doc.id} className="bg-white border border-gray-200 rounded-xl px-4 py-3 flex items-center gap-3 hover:border-gray-300 transition-colors">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1">
                  <span className="font-medium text-sm text-gray-900 truncate">{doc.original_filename}</span>
                  <StatusBadge status={doc.status} />
                </div>
                <div className="flex items-center gap-3 text-xs text-gray-400">
                  <span>{formatBytes(doc.size_bytes)}</span>
                  <span>{new Date(doc.created_at).toLocaleDateString('de-DE')}</span>
                  {doc.tags.length > 0
                    ? doc.tags.map(t => <TagPill key={t.slot} name={t.name} color={t.color} />)
                    : <span className="italic text-orange-400">Keine Tags</span>
                  }
                </div>
              </div>
              <div className="flex items-center gap-1 shrink-0">
                <button onClick={() => setPreviewDoc(doc)}
                  className="p-1.5 text-gray-400 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors" title="Vorschau">
                  👁
                </button>
                <a href={downloadUrl(doc.id)} target="_blank"
                  className="p-1.5 text-gray-400 hover:text-green-600 hover:bg-green-50 rounded-lg transition-colors" title="Download">
                  ⬇
                </a>
                <button onClick={() => setTagDoc(doc)}
                  className="p-1.5 text-gray-400 hover:text-purple-600 hover:bg-purple-50 rounded-lg transition-colors" title="Tags">
                  🏷
                </button>
                <button onClick={() => handleReindex(doc.id)}
                  className="p-1.5 text-gray-400 hover:text-yellow-600 hover:bg-yellow-50 rounded-lg transition-colors" title="Re-Index">
                  🔄
                </button>
                <button onClick={() => handleDelete(doc.id)}
                  className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors" title="Löschen">
                  🗑
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Pagination */}
      <div className="flex items-center gap-2 mt-4">
        <button onClick={() => setOffset(o => Math.max(0, o - LIMIT))} disabled={offset === 0}
          className="text-sm px-3 py-1.5 border border-gray-300 rounded-lg disabled:opacity-40 hover:bg-gray-50 transition-colors">
          ← Zurück
        </button>
        <span className="text-sm text-gray-500">ab {offset + 1}</span>
        <button onClick={() => setOffset(o => o + LIMIT)} disabled={docs.length < LIMIT}
          className="text-sm px-3 py-1.5 border border-gray-300 rounded-lg disabled:opacity-40 hover:bg-gray-50 transition-colors">
          Weiter →
        </button>
      </div>

      {/* Tag-Dialog */}
      {tagDoc && (
        <TagDialog doc={tagDoc} tags={tags} onClose={() => setTagDoc(null)} onSaved={load} />
      )}

      {/* Preview-Modal */}
      {previewDoc && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4" onClick={() => setPreviewDoc(null)}>
          <div className="bg-white rounded-xl shadow-xl w-full max-w-4xl h-[85vh] flex flex-col" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200">
              <span className="font-medium text-sm text-gray-800">{previewDoc.original_filename}</span>
              <button onClick={() => setPreviewDoc(null)} className="text-gray-400 hover:text-gray-600 text-xl">✕</button>
            </div>
            <div className="flex-1 overflow-hidden">
              <iframe
                src={previewUrl(previewDoc.id)}
                className="w-full h-full border-0"
                title={previewDoc.original_filename}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
