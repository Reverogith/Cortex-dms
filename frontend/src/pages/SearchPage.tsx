import { useState } from 'react'
import { search } from '../api'
import type { SearchResult } from '../types'

export default function SearchPage() {
  const [query, setQuery] = useState('')
  const [mode, setMode] = useState<'hybrid' | 'keyword' | 'semantic'>('hybrid')
  const [results, setResults] = useState<SearchResult[]>([])
  const [loading, setLoading] = useState(false)
  const [searched, setSearched] = useState(false)
  const [error, setError] = useState('')

  const doSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim()) return
    setLoading(true)
    setError('')
    try {
      const r = await search(query, mode)
      setResults(r)
      setSearched(true)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="p-6 max-w-3xl">
      <h2 className="text-xl font-semibold text-gray-900 mb-6">Suche</h2>

      <form onSubmit={doSearch} className="flex gap-2 mb-4">
        <input
          type="text" value={query} onChange={e => setQuery(e.target.value)}
          placeholder="Suchanfrage eingeben…"
          className="flex-1 border border-gray-300 rounded-lg px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          autoFocus
        />
        <select value={mode} onChange={e => setMode(e.target.value as any)}
          className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
          <option value="hybrid">Hybrid</option>
          <option value="keyword">Keyword</option>
          <option value="semantic">Semantisch</option>
        </select>
        <button type="submit" disabled={loading}
          className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-5 py-2 rounded-lg text-sm font-medium transition-colors">
          {loading ? '…' : 'Suchen'}
        </button>
      </form>

      <p className="text-xs text-gray-400 mb-6">
        <strong>Hybrid</strong>: FTS5 + Semantisch (RRF) ·
        <strong> Keyword</strong>: FTS5 BM25 ·
        <strong> Semantisch</strong>: Cosinus-Ähnlichkeit
      </p>

      {error && <p className="text-sm text-red-600 mb-4">{error}</p>}

      {searched && results.length === 0 && (
        <div className="text-center py-12 text-gray-400">Keine Ergebnisse für „{query}"</div>
      )}

      <div className="space-y-3">
        {results.map((r, i) => (
          <div key={r.document_id} className="bg-white border border-gray-200 rounded-xl p-4 hover:border-blue-200 transition-colors">
            <div className="flex items-start justify-between gap-2 mb-2">
              <div>
                <span className="text-xs text-gray-400 mr-2">#{i + 1}</span>
                <span className="font-medium text-sm text-gray-900">{r.filename}</span>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                {r.tags.map(t => (
                  <span key={t.slot} className="text-xs px-2 py-0.5 bg-gray-100 text-gray-600 rounded-full">{t.name}</span>
                ))}
                <span className="text-xs text-gray-400 font-mono">{r.score.toFixed(4)}</span>
              </div>
            </div>
            <p className="text-sm text-gray-600 leading-relaxed">{r.snippet}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
