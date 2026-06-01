import { useState, useEffect } from 'react'
import { listTags, createTag, deleteTag } from '../api'
import type { Tag } from '../types'

const COLORS = ['#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6', '#EC4899', '#6B7280']

export default function TagsPage() {
  const [tags, setTags] = useState<Tag[]>([])
  const [name, setName] = useState('')
  const [color, setColor] = useState(COLORS[0])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const load = () => listTags().then(setTags)
  useEffect(() => { load() }, [])

  const add = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim()) return
    setLoading(true)
    setError('')
    try {
      await createTag(name.trim(), color)
      setName('')
      load()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const remove = async (id: number) => {
    try {
      await deleteTag(id)
      load()
    } catch (e: any) {
      setError(e.message)
    }
  }

  return (
    <div className="p-6 max-w-lg">
      <h2 className="text-xl font-semibold text-gray-900 mb-6">Tags verwalten</h2>

      <form onSubmit={add} className="bg-white border border-gray-200 rounded-xl p-4 mb-6">
        <h3 className="font-medium text-sm text-gray-700 mb-3">Neuen Tag anlegen</h3>
        <div className="flex gap-2 mb-3">
          <input
            type="text" value={name} onChange={e => setName(e.target.value)}
            placeholder="Tag-Name (z. B. Rechnung)"
            className="flex-1 border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <input
            type="color" value={color} onChange={e => setColor(e.target.value)}
            className="w-10 h-8 border border-gray-300 rounded-lg cursor-pointer"
            title="Farbe wählen"
          />
        </div>
        <div className="flex gap-1.5 mb-3">
          {COLORS.map(c => (
            <button key={c} type="button" onClick={() => setColor(c)}
              className={`w-6 h-6 rounded-full border-2 transition-all ${color === c ? 'border-gray-800 scale-110' : 'border-transparent'}`}
              style={{ backgroundColor: c }} />
          ))}
        </div>
        {error && <p className="text-xs text-red-600 mb-2">{error}</p>}
        <button type="submit" disabled={loading || !name.trim()}
          className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm py-1.5 rounded-lg transition-colors">
          Tag anlegen
        </button>
      </form>

      <div className="space-y-2">
        {tags.map(tag => (
          <div key={tag.id} className="bg-white border border-gray-200 rounded-xl px-4 py-3 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <span className="w-3 h-3 rounded-full shrink-0" style={{ backgroundColor: tag.color || '#9CA3AF' }} />
              <span className="font-medium text-sm text-gray-900">{tag.name}</span>
              <span className="text-xs text-gray-400">#{tag.id}</span>
            </div>
            <button onClick={() => remove(tag.id)}
              className="text-gray-400 hover:text-red-500 text-sm transition-colors" title="Löschen">
              🗑
            </button>
          </div>
        ))}
        {tags.length === 0 && (
          <p className="text-center text-gray-400 text-sm py-8">Noch keine Tags angelegt.</p>
        )}
      </div>
    </div>
  )
}
