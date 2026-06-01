import { useState, useEffect } from 'react'
import { getHardware, getRecommendation } from '../api'
import type { HardwareInfo, Recommendation } from '../types'

function MB(mb: number) { return (mb / 1024).toFixed(1) + ' GB' }

export default function SettingsPage() {
  const [hw, setHw] = useState<HardwareInfo | null>(null)
  const [rec, setRec] = useState<Recommendation | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([getHardware(), getRecommendation()])
      .then(([h, r]) => { setHw(h); setRec(r) })
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="p-6 text-gray-400">Laden…</div>

  const tierColor = { low: 'text-orange-600 bg-orange-50', mid: 'text-blue-600 bg-blue-50', high: 'text-green-600 bg-green-50' }

  return (
    <div className="p-6 max-w-2xl space-y-6">
      <h2 className="text-xl font-semibold text-gray-900">Einstellungen & Hardware</h2>

      {/* Hardware */}
      {hw && (
        <div className="bg-white border border-gray-200 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-medium text-gray-900">Hardware</h3>
            <span className={`text-xs font-bold px-2.5 py-1 rounded-full uppercase ${tierColor[hw.tier as keyof typeof tierColor] || 'bg-gray-100 text-gray-600'}`}>
              {hw.tier} Tier
            </span>
          </div>
          <div className="grid grid-cols-2 gap-y-2 text-sm">
            <span className="text-gray-500">GPU</span>
            <span className="text-gray-900 font-medium">{hw.gpu_name || '—'}</span>
            <span className="text-gray-500">VRAM</span>
            <span className="text-gray-900">{hw.vram_total_mb > 0 ? MB(hw.vram_total_mb) : '—'}</span>
            <span className="text-gray-500">RAM</span>
            <span className="text-gray-900">{MB(hw.ram_total_mb)}</span>
            <span className="text-gray-500">CPU</span>
            <span className="text-gray-900 truncate">{hw.cpu_name} ({hw.cpu_cores} Kerne)</span>
          </div>
          {hw.warnings.length > 0 && (
            <div className="mt-3 space-y-1">
              {hw.warnings.map((w, i) => (
                <p key={i} className="text-xs text-orange-600 bg-orange-50 rounded-lg px-3 py-1.5">⚠ {w}</p>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Modell-Empfehlung */}
      {rec && (
        <div className="bg-white border border-gray-200 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-medium text-gray-900">Modell-Empfehlung</h3>
            <span className={`text-xs px-2.5 py-1 rounded-full font-medium ${rec.ollama_running ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
              Ollama {rec.ollama_running ? 'läuft' : 'offline'}
            </span>
          </div>
          <div className="space-y-2">
            {[
              { label: 'LLM', model: rec.llm, avail: rec.llm_available },
              { label: 'Embeddings', model: rec.embedding, avail: rec.embedding_available },
              { label: 'Vision', model: rec.vision, avail: rec.vision_available },
            ].map(({ label, model, avail }) => (
              <div key={label} className="flex items-center justify-between text-sm">
                <span className="text-gray-500 w-24">{label}</span>
                <span className="flex-1 font-mono text-gray-900">{model}</span>
                <span className={`text-xs px-2 py-0.5 rounded-full ${avail ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
                  {avail ? 'lokal' : 'fehlt'}
                </span>
              </div>
            ))}
          </div>
          <p className="text-xs text-gray-400 mt-3">VRAM-Schätzung: {rec.vram_estimate_gb} GB</p>
          {rec.warnings.map((w, i) => (
            <p key={i} className="text-xs text-orange-600 bg-orange-50 rounded-lg px-3 py-1.5 mt-2">⚠ {w}</p>
          ))}
          {!rec.ollama_running && (
            <p className="text-xs text-red-600 bg-red-50 rounded-lg px-3 py-1.5 mt-2">
              Ollama ist nicht erreichbar. Bitte <code>ollama serve</code> ausführen.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
