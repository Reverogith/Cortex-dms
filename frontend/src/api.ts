import type { Document, Tag, SearchResult, HardwareInfo, Recommendation, User } from './types'

const BASE = '/api'

function getToken(): string {
  return localStorage.getItem('token') || ''
}

function headers(extra?: Record<string, string>): HeadersInit {
  return { Authorization: `Bearer ${getToken()}`, ...extra }
}

async function req<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    headers: headers(options?.body instanceof FormData ? undefined : { 'Content-Type': 'application/json' }),
    ...options,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || res.statusText)
  }
  if (res.status === 204) return undefined as T
  return res.json()
}

// Auth
export const login = (username: string, password: string) =>
  req<{ access_token: string }>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })

export const register = (username: string, password: string) =>
  req<User>('/auth/register', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })

export const getMe = () => req<User>('/auth/me')

// Documents
export const listDocuments = (params?: { tag1?: string; tag2?: string; limit?: number; offset?: number }) => {
  const q = new URLSearchParams()
  if (params?.tag1) q.set('tag1', params.tag1)
  if (params?.tag2) q.set('tag2', params.tag2)
  if (params?.limit) q.set('limit', String(params.limit))
  if (params?.offset) q.set('offset', String(params.offset))
  return req<Document[]>(`/documents${q.size ? '?' + q : ''}`)
}

export const getDocument = (id: number) => req<Document>(`/documents/${id}`)

export const uploadDocument = (file: File) => {
  const fd = new FormData()
  fd.append('file', file)
  return fetch(BASE + '/documents/upload', { method: 'POST', headers: { Authorization: `Bearer ${getToken()}` }, body: fd })
    .then(r => r.json())
}

export const deleteDocument = (id: number) => req<void>(`/documents/${id}`, { method: 'DELETE' })

export const setDocumentTags = (id: number, tag1_id: number, tag2_id: number) =>
  req<Document>(`/documents/${id}/tags`, {
    method: 'PUT',
    body: JSON.stringify({ tag1_id, tag2_id }),
  })

export const suggestTags = (id: number) =>
  req<{ tag1_id: number; tag1_name: string; tag2_id: number; tag2_name: string; hint: string }>(
    `/documents/${id}/suggest-tags`,
    { method: 'POST' }
  )

export const reindexDocument = (id: number) =>
  req<{ detail: string }>(`/documents/${id}/reindex`, { method: 'POST' })

export const previewUrl = (id: number) => `${BASE}/documents/${id}/preview?token=${getToken()}`
export const downloadUrl = (id: number) => `${BASE}/documents/${id}/download`

// Tags
export const listTags = () => req<Tag[]>('/tags')
export const createTag = (name: string, color?: string) =>
  req<Tag>('/tags', { method: 'POST', body: JSON.stringify({ name, color }) })
export const deleteTag = (id: number) => req<void>(`/tags/${id}`, { method: 'DELETE' })

// Search
export const search = (q: string, mode = 'hybrid', tag1?: string, tag2?: string, top_k = 20) => {
  const params = new URLSearchParams({ q, mode, top_k: String(top_k) })
  if (tag1) params.set('tag1', tag1)
  if (tag2) params.set('tag2', tag2)
  return req<SearchResult[]>(`/search?${params}`)
}

// System
export const getHardware = () => req<HardwareInfo>('/system/hardware')
export const getRecommendation = () => req<Recommendation>('/system/recommendation')

// Batch upload
export const startBatchUpload = (files: File[]) => {
  const fd = new FormData()
  files.forEach(f => fd.append('files', f))
  return fetch(BASE + '/upload/batch', {
    method: 'POST',
    headers: { Authorization: `Bearer ${getToken()}` },
    body: fd,
  }).then(r => r.json())
}

export const batchWsUrl = (jobId: string) =>
  `ws://127.0.0.1:8000/api/upload/ws/${jobId}?token=${getToken()}`
