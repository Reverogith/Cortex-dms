import { useState, useRef, useCallback } from 'react'
import { uploadDocument, startBatchUpload, batchWsUrl } from '../api'

interface ProgressEvent {
  type: string
  current?: number
  total?: number
  filename?: string
  doc_id?: number
  duplicate?: boolean
  error?: string
  success?: number
  duplicates?: number
  errors?: number
}

export default function UploadPage() {
  const [dragOver, setDragOver] = useState(false)
  const [singleFile, setSingleFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [result, setResult] = useState<string>('')
  const [events, setEvents] = useState<ProgressEvent[]>([])
  const [batchFiles, setBatchFiles] = useState<File[]>([])
  const [batchRunning, setBatchRunning] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const batchRef = useRef<HTMLInputElement>(null)

  // Single upload
  const handleSingle = async () => {
    if (!singleFile) return
    setUploading(true)
    setResult('')
    try {
      const d = await uploadDocument(singleFile)
      if (d.id) setResult(`Hochgeladen: ${d.original_filename} (ID ${d.id})`)
      else setResult(d.detail || 'Fehler')
    } catch (e: any) {
      setResult('Fehler: ' + e.message)
    } finally {
      setUploading(false)
    }
  }

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const files = Array.from(e.dataTransfer.files)
    if (files.length === 1) setSingleFile(files[0])
    else setBatchFiles(files)
  }, [])

  // Batch upload + WebSocket
  const handleBatch = async () => {
    if (!batchFiles.length) return
    setBatchRunning(true)
    setEvents([])
    try {
      const res = await startBatchUpload(batchFiles)
      if (!res.job_id) { setEvents([{ type: 'file_error', error: res.detail || 'Fehler beim Start' }]); return }

      const ws = new WebSocket(batchWsUrl(res.job_id))
      ws.onmessage = e => {
        const ev: ProgressEvent = JSON.parse(e.data)
        setEvents(prev => [...prev, ev])
        if (ev.type === 'done') ws.close()
      }
      ws.onerror = () => setEvents(prev => [...prev, { type: 'file_error', error: 'WebSocket-Fehler' }])
      ws.onclose = () => setBatchRunning(false)
    } catch (e: any) {
      setEvents([{ type: 'file_error', error: e.message }])
      setBatchRunning(false)
    }
  }

  return (
    <div className="p-6 max-w-2xl">
      <h2 className="text-xl font-semibold text-gray-900 mb-6">Hochladen</h2>

      {/* Drop-Zone */}
      <div
        onDrop={onDrop}
        onDragOver={e => { e.preventDefault(); setDragOver(true) }}
        onDragLeave={() => setDragOver(false)}
        className={`border-2 border-dashed rounded-xl p-10 text-center transition-colors mb-6 ${
          dragOver ? 'border-blue-400 bg-blue-50' : 'border-gray-300 hover:border-gray-400'
        }`}
      >
        <p className="text-gray-500 text-sm mb-2">Dateien hierher ziehen</p>
        <p className="text-gray-400 text-xs mb-4">oder auswählen</p>
        <div className="flex justify-center gap-3">
          <button onClick={() => fileRef.current?.click()}
            className="text-sm px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors">
            Einzelne Datei
          </button>
          <button onClick={() => batchRef.current?.click()}
            className="text-sm px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors">
            Mehrere Dateien
          </button>
        </div>
        <input ref={fileRef} type="file" className="hidden" onChange={e => setSingleFile(e.target.files?.[0] || null)} />
        <input ref={batchRef} type="file" multiple className="hidden" onChange={e => setBatchFiles(Array.from(e.target.files || []))} />
      </div>

      {/* Single File */}
      {singleFile && (
        <div className="bg-white border border-gray-200 rounded-xl p-4 mb-4">
          <div className="flex items-center justify-between mb-3">
            <div>
              <p className="font-medium text-sm text-gray-900">{singleFile.name}</p>
              <p className="text-xs text-gray-400">{(singleFile.size / 1024).toFixed(1)} KB</p>
            </div>
            <button onClick={() => setSingleFile(null)} className="text-gray-400 hover:text-gray-600">✕</button>
          </div>
          <button onClick={handleSingle} disabled={uploading}
            className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm py-2 rounded-lg transition-colors">
            {uploading ? 'Hochladen…' : 'Hochladen'}
          </button>
          {result && <p className="text-sm mt-2 text-gray-600">{result}</p>}
        </div>
      )}

      {/* Batch */}
      {batchFiles.length > 0 && (
        <div className="bg-white border border-gray-200 rounded-xl p-4 mb-4">
          <div className="flex items-center justify-between mb-3">
            <p className="font-medium text-sm text-gray-900">{batchFiles.length} Dateien ausgewählt</p>
            <button onClick={() => setBatchFiles([])} className="text-gray-400 hover:text-gray-600 text-xs">Zurücksetzen</button>
          </div>
          <div className="max-h-32 overflow-y-auto mb-3 space-y-1">
            {batchFiles.map((f, i) => (
              <p key={i} className="text-xs text-gray-500 truncate">{f.name}</p>
            ))}
          </div>
          <button onClick={handleBatch} disabled={batchRunning}
            className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm py-2 rounded-lg transition-colors">
            {batchRunning ? 'Läuft…' : 'Batch-Upload starten'}
          </button>
        </div>
      )}

      {/* Progress Events */}
      {events.length > 0 && (
        <div className="bg-gray-900 rounded-xl p-4 font-mono text-xs space-y-1 max-h-64 overflow-y-auto">
          {events.map((ev, i) => {
            if (ev.type === 'progress')
              return <p key={i} className="text-gray-400">[{ev.current}/{ev.total}] {ev.filename}</p>
            if (ev.type === 'file_done')
              return <p key={i} className={ev.duplicate ? 'text-yellow-400' : 'text-green-400'}>
                ✓ {ev.filename} {ev.duplicate ? '(Duplikat)' : `→ ID ${ev.doc_id}`}
              </p>
            if (ev.type === 'file_error')
              return <p key={i} className="text-red-400">✗ {ev.filename}: {ev.error}</p>
            if (ev.type === 'done')
              return <p key={i} className="text-blue-400 font-bold">
                Fertig: {ev.success} neu · {ev.duplicates} Duplikate · {ev.errors} Fehler
              </p>
            return null
          })}
        </div>
      )}
    </div>
  )
}
