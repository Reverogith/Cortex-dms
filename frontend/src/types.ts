export interface TagSlot {
  id: number
  name: string
  color: string | null
  slot: number
}

export interface Document {
  id: number
  original_filename: string
  mime_type: string
  file_hash: string
  size_bytes: number
  page_count: number | null
  status: string
  created_at: string
  indexed_at: string | null
  tags: TagSlot[]
}

export interface Tag {
  id: number
  name: string
  color: string | null
}

export interface SearchResult {
  document_id: number
  filename: string
  score: number
  snippet: string
  tags: TagSlot[]
}

export interface HardwareInfo {
  gpu_vendor: string
  gpu_name: string
  vram_total_mb: number
  vram_free_mb: number
  ram_total_mb: number
  cpu_cores: number
  cpu_name: string
  tier: string
  warnings: string[]
}

export interface Recommendation {
  tier: string
  llm: string
  embedding: string
  vision: string
  vram_estimate_gb: number
  llm_available: boolean
  embedding_available: boolean
  vision_available: boolean
  ollama_running: boolean
  warnings: string[]
}

export interface User {
  id: number
  username: string
  role: string
}
