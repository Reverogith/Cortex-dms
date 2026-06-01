# Architektur-Prompt: Lokales, KI-gestütztes Dokumenten-Management-System (DMS)

> Diese Datei dient als **Master-Kontext** für die Entwicklung. Sie gehört in den Projekt-Root als `CLAUDE.md`, damit der Gesamtkontext über alle Sessions erhalten bleibt. Sie beschreibt **Architektur, Tech-Stack und Konventionen** – nicht den vollständigen Code. Implementiert wird anschließend Feature für Feature (siehe „Build-Reihenfolge").

## Grundregeln
1. Erstelle nur dann Code, wenn du zu min. 95% sicher bist, was der Nutzer möchte
2. Nutze Sub-Agenten für die jeweiligen Aufgaben. Wähle deren Model selbständig aus.
3. Erst erkunden, dann planen, dann codieren — Springe nicht direkt zum Codieren; lies relevante Dateien und erstelle einen Plan 
4. Überprüfe nachdem du ein neuen Codeabschnitt erstellt ober er korrekt funktioniert.
5. Verändere keinen Code, der nicht zum aktuellen Problem gehört
6. Ask if unsure, flag uncertainties explicitly 
7. Schreibe immer Tests vor Implementierung
8. Halte CLAUDE.md prägnant (<500 Zeilen) 
9. Benutze /clear zwischen nicht-verwandten Tasks
10. Wird /clear ausgeführt, aktualisiere die CLAUDE.md mit dem aktuellen Projektstand
---

## 1. Projektüberblick & Kernprinzipien

Ein **vollständig offline-fähiges**, KI-gestütztes Dokumenten-Management-System mit Client-Server-Struktur für mehrere Nutzer.

**Nicht verhandelbare Prinzipien:**

1. **Offline-First / Kein externer API-Call zur Laufzeit.** Keine Cloud-LLMs, kein Telemetrie-Versand, keine externen Embeddings-APIs. Sämtliche KI-Inferenz läuft lokal über **Ollama**. Einzige erlaubte Online-Aktion: einmaliger Modell-Download bei der Ersteinrichtung (muss explizit vom Nutzer ausgelöst werden und klar als solcher gekennzeichnet sein).
2. **Datenschutz by Design.** Dokumente, Metadaten und Embeddings verlassen niemals die Maschine bzw. das lokale Netz. Keine Pfade, Dateinamen oder Inhalte in Logs, die nach außen gehen könnten.
3. **Hardware-adaptiv.** Das System erkennt die vorhandene Hardware und passt die Modellauswahl automatisch an (Low / Mid / High Tier).

---

## 2. Architektur-Grundsatzentscheidung (FESTGELEGT)

**Gewählt: Web-App (Variante B).** Frontend = **React-Web-UI**, Backend = **FastAPI** auf der zentralen Maschine. Mehrere Nutzer greifen über den Browser im lokalen Netz zu.

Daraus folgt für die ursprünglichen Anforderungen 9 und 10:

- **Feature 9 „Datei öffnen" = Vorschau im Browser + Download-Button.** Kein Öffnen im OS-Standardprogramm des Client-Rechners (Browser-Sandbox lässt das nicht zu).
- **Feature 10 „Dateipfad öffnen" entfällt für normale Nutzer.** Begründung: Der entfernte Client hat keinen Zugriff auf das Server-Dateisystem; ein Server-Prozess kann keinen Explorer auf dem Client-Rechner öffnen. Optional später: ein Admin-/Wartungsmodus, der den Speicherpfad **anzeigt** (als Text), nicht öffnet.
- Die **strukturierte Server-Ablage** (Tag1/Tag2-Ordner, siehe Abschnitt 7) bleibt vollständig erhalten – die Strukturierung passiert serverseitig beim Upload.

> Die OS-/Datei-Operationen trotzdem in einer isolierten Schicht (`os_integration.py`) kapseln, damit ein späterer optionaler Desktop-Client (Tauri) ohne Umbau des Backends nachgerüstet werden könnte.

---

## 3. Tech-Stack

| Schicht | Technologie | Begründung |
|---|---|---|
| KI-Runtime | **Ollama** (lokaler Daemon) | Offline, GPU-Offload automatisch, ein einziger Endpoint für LLM + Embeddings + Vision |
| Backend | **Python 3.11+ / FastAPI** | Bestes ML-Ökosystem, async, automatische OpenAPI-Doku |
| Metadaten-DB | **SQLite** (Start) → optional PostgreSQL | Lokal, zero-config; Postgres erst bei hoher Nutzerlast |
| Vektor-Index | **sqlite-vec** oder **ChromaDB** (embedded) | Vollständig lokal, keine separate Server-Komponente nötig |
| Text-Extraktion | `pypdf`/`pdfplumber`, `python-docx`, `python-pptx`, `openpyxl`, Vision-Modell für Scans/Bilder | Pro Dateityp passende Extraktion |
| Hardware-Erkennung | `psutil`, `nvidia-ml-py` (pynvml), `platform` | RAM/CPU + NVIDIA-VRAM + Apple Silicon / AMD |
| Frontend | **React** (Web-UI) | Variante B (Abschnitt 2) |
| Office-Vorschau | **LibreOffice headless** (`soffice --convert-to pdf`) | Lokale Konvertierung von docx/xlsx/pptx → PDF, offline |
| Auth | Session-Token (z. B. FastAPI + signierte Cookies/JWT, lokal) | Mehrnutzer-Trennung |

**Sprache der Codebasis:** Kommentare und Doku auf Deutsch oder Englisch – einheitlich festlegen. Empfehlung: Code/Variablen Englisch, UI-Texte Deutsch (i18n-fähig halten).

---

## 4. Systemarchitektur (Komponenten)

```
┌─────────────────────────────────────────────────────────┐
│  CLIENT (React-Web-UI)                                   │
│  Upload · Suche · Tag-Filter · Preview · Einstellungen   │
└───────────────────────────┬─────────────────────────────┘
                            │ HTTP / WebSocket (lokal/LAN)
┌───────────────────────────┴─────────────────────────────┐
│  FASTAPI-SERVER                                          │
│  ┌──────────┐ ┌───────────┐ ┌──────────┐ ┌────────────┐ │
│  │ Auth     │ │ Documents │ │ Search   │ │ Settings/  │ │
│  │ Service  │ │ Service   │ │ Service  │ │ Hardware   │ │
│  └──────────┘ └─────┬─────┘ └────┬─────┘ └─────┬──────┘ │
│                     │            │             │        │
│  ┌──────────────────┴────────────┴─────────────┴──────┐ │
│  │ Ingestion-Pipeline (Extraktion→Embedding→Tagging)  │ │
│  └────────────────────────┬───────────────────────────┘ │
└──────────┬────────────────┼──────────────────┬──────────┘
           │                │                  │
   ┌───────┴──────┐  ┌──────┴───────┐   ┌──────┴───────┐
   │ SQLite       │  │ Vektor-Index │   │ OLLAMA       │
   │ (Metadaten,  │  │ (Embeddings) │   │ LLM/Embed/   │
   │  Tags, User) │  │              │   │ Vision lokal │
   └──────────────┘  └──────────────┘   └──────────────┘
           │
   ┌───────┴──────────────────────────────┐
   │ Dateispeicher (Ordnerstruktur auf FS) │
   └───────────────────────────────────────┘
```

---

## 5. Datenmodell (SQLite)

```sql
-- Nutzer (Mehrnutzer-Trennung)
users(id, username, password_hash, role, created_at)

-- Dokumente
documents(
  id, owner_id, original_filename, stored_path, mime_type,
  file_hash,            -- SHA-256, Duplikaterkennung
  size_bytes, page_count,
  extracted_text,       -- volltext für Keyword-Suche (FTS5)
  created_at, indexed_at, status  -- status: uploaded|processing|ready|error
)

-- Genau 2 Tags pro Dokument (Anforderung 3)
tags(id, name, color)
document_tags(document_id, tag_id, slot)  -- slot ∈ {1,2}, UNIQUE(document_id, slot)

-- Volltext-Index für Keyword-Suche
-- FTS5 virtuelle Tabelle auf documents.extracted_text + original_filename

-- Embeddings: im Vektor-Index (sqlite-vec/Chroma), referenziert document_id + chunk_id
```

**Tag-Regel (Anforderung 3):** Pro Dokument **exakt zwei Tags – verpflichtend**. Upload gilt erst als abgeschlossen, wenn beide Slots gesetzt sind (UI erzwingt das). Beide Slots sind `NOT NULL`. Tags können vom Nutzer manuell gesetzt **und/oder** per LLM vorgeschlagen werden (LLM bekommt Auszug aus `extracted_text` und schlägt zwei passende Tags vor, Nutzer bestätigt/überschreibt). Da beide Tags Pflicht sind, ist die Ordnerstruktur (Tag1/Tag2) immer vollständig.

---

## 6. Projekt-Ordnerstruktur

```
dms/
├── CLAUDE.md                  # diese Datei
├── docker-compose.yml         # optional: Ollama + App
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI-Einstieg
│   │   ├── config.py          # Pfade, Tier-Mapping, Settings
│   │   ├── db/                # SQLite-Modelle, Migrationen, FTS5
│   │   ├── services/
│   │   │   ├── auth.py
│   │   │   ├── documents.py   # CRUD, Upload, Löschen, Öffnen
│   │   │   ├── ingestion.py   # Extraktion → Embedding → Tagging
│   │   │   ├── search.py      # hybride Suche + Tag-Filter
│   │   │   ├── hardware.py    # GPU/RAM-Erkennung
│   │   │   └── ollama_client.py
│   │   ├── extractors/        # je Dateityp ein Modul
│   │   └── api/               # Router pro Feature
│   └── requirements.txt
├── frontend/                  # React (Web-UI)
└── storage/
    ├── files/                 # physische Ablage (siehe Abschnitt 7)
    ├── previews/              # gecachte PDF-Vorschauen von Office-Dateien
    └── models/                # optional lokaler Modell-Cache
```

---

## 7. Dateispeicher & Ordnerstruktur der Dokumente (Anforderung 6)

Physische Ablage entkoppelt vom Original-Dateinamen (Kollisions- und Sicherheitsschutz):

```
storage/files/<owner_id>/<tag1>/<tag2>/<file_hash>.<ext>
```

- Gespeichert wird unter dem **File-Hash**, der ursprüngliche Name bleibt in der DB.
- Die menschenlesbare „passende Ordnerstruktur" wird **aus den zwei Tags** abgeleitet (Tag1 = Hauptkategorie, Tag2 = Unterkategorie). Alternative Schemata (nach Datum, nach Typ) als Konfig-Option vorsehen.
- Beim Verschieben/Umtaggen wird die Datei physisch in den passenden Ordner verschoben und der DB-Pfad aktualisiert.

---

## 8. KI-Layer (Ollama) & Modell-Tiers

Alle Modelle laufen über den lokalen Ollama-Daemon (`http://localhost:11434`). Drei Rollen: **Generierung (LLM)**, **Embeddings**, **Vision**.

> Die konkreten Modellnamen in einer **editierbaren Mapping-Datei** halten (`config.py` / `model_tiers.yaml`), da sich Modelle schnell ändern. Untenstehend ein sinnvoller Startwert (Stand 2026, Q4_K_M-Quantisierung als Default).

| Tier | Bedingung (Richtwert) | LLM | Embeddings | Vision |
|---|---|---|---|---|
| **Low** | CPU-only oder < 8 GB VRAM | `phi4-mini` (3.8B) / `llama3.2:3b` | `nomic-embed-text` | `moondream` / `llava:7b` |
| **Mid** | 8–16 GB VRAM | `llama3.3:8b` / `qwen3:8b` | `nomic-embed-text` oder `bge-m3` | `qwen2.5-vl:7b` |
| **High** | 24 GB+ VRAM | `llama3.3:70b` / `qwen3:32b` | `bge-m3` / `mxbai-embed-large` | `qwen2.5-vl:32b`+ |

**Hinweise für deutschsprachige Dokumente:** `bge-m3` ist mehrsprachig und für hybride (semantische + Keyword-) Suche stark – über alle Tiers eine valide Embeddings-Wahl. Für Scans/Tabellen/Diagramme ist `qwen2.5-vl` der OCR-/Struktur-Spezialist.

**VRAM-Faustregel (Q4_K_M):** ca. 0,6 GB pro Mrd. Parameter + 2–4 GB Overhead, plus KV-Cache (wächst mit Kontextlänge). Beim Tiering Headroom einplanen, sonst lagert Ollama Layer auf RAM aus → langsam. Vision-Encoder belegen zusätzlich ~1,4 GB fix.

---

## 9. Hardware-Erkennung & Empfehlung (Anforderung 7.1–7.3)

`services/hardware.py` ermittelt beim ersten Start und auf Anfrage:

1. **GPU/VRAM:** `nvidia-ml-py` (NVIDIA), `platform`/`sysctl` für Apple Silicon (Unified Memory), `rocm-smi`/Fallback für AMD. Erkennen: Hersteller, Modell, Gesamt-VRAM, freier VRAM.
2. **System-RAM & CPU:** `psutil` (Gesamt-RAM, Kerne).
3. **Tier-Bestimmung:** Logik (siehe Tabelle Abschnitt 8) → liefert empfohlenes Tier.
4. **Empfehlungsanzeige (7.3):** Endpoint `GET /api/system/recommendation` gibt zurück: erkannte Hardware + empfohlenes LLM/Embedding/Vision + geschätzter VRAM-Bedarf + Warnung bei knappem Speicher. UI zeigt das in den Einstellungen, Nutzer kann die Auswahl manuell überschreiben.
5. **Modell-Verfügbarkeit:** Prüfen, welche empfohlenen Modelle bereits lokal in Ollama vorhanden sind (`/api/tags`); fehlende mit „jetzt herunterladen"-Button (einziger erlaubter Online-Schritt).

```
GET /api/system/hardware        → {gpu, vram_total, vram_free, ram, cpu_cores, tier}
GET /api/system/recommendation  → {tier, llm, embedding, vision, vram_estimate, warnings[]}
POST /api/system/models/pull    → startet Ollama-Pull (Stream-Status)
```

---

## 10. Ingestion-Pipeline

Beim Upload (Anforderung 2 – Einzeldatei **und** Ordnerauswahl):

1. **Empfang & Hashing** → Duplikat-Check über `file_hash`.
2. **Speichern** in `storage/files/...` (Status `processing`).
3. **Text-Extraktion** je MIME-Typ; bei Bildern/Scans → Vision-Modell (OCR/Beschreibung).
4. **Chunking** des Texts (z. B. 512–1024 Tokens, Overlap).
5. **Embeddings** pro Chunk über Ollama → Vektor-Index.
6. **Auto-Tagging** (optional): LLM schlägt 2 Tags vor.
7. **Volltext** in FTS5 ablegen, Status `ready`.

Ordner-Upload: rekursiv einlesen, jede Datei einzeln durch die Pipeline; Fortschritt per WebSocket an die UI streamen.

---

## 11. Such-Architektur (Anforderung 4)

**Hybride Suche**, in einem Endpoint kombinierbar:

- **Semantisch:** Query → Embedding → Vektor-Ähnlichkeit (Top-k Chunks).
- **Keyword:** FTS5 über `extracted_text` + Dateiname.
- **Fusion:** Ergebnisse mergen (z. B. Reciprocal Rank Fusion).
- **Tag-Filter (optional):** Vor- oder Nachfilterung nach Tag1/Tag2. „Mit und ohne Filter" = Tag-Parameter ist optional.

```
GET /api/search?q=...&tag1=...&tag2=...&mode=hybrid|semantic|keyword
→ Liste {document_id, score, snippet, tags, filename}
```

---

## 12. API-Endpunkte (Überblick, alle 10 Anforderungen)

| Feature | Endpoint(s) |
|---|---|
| (1) Auth/Mehrnutzer | `POST /api/auth/login`, `/logout`, `GET /api/auth/me` |
| (2) Upload Einzel/Ordner | `POST /api/documents/upload` (multipart, mehrere Dateien) |
| (3) 2 Tags setzen | `PUT /api/documents/{id}/tags` (slot1, slot2) |
| (4) Suche +/- Tag-Filter | `GET /api/search` |
| (5) Preview | `GET /api/documents/{id}/preview` (PDF/Bild/Text inline; Office → serverseitig nach PDF konvertiert, Ergebnis gecacht) |
| (6) Ordnerstruktur | intern in `documents.py` (Abschnitt 7) |
| (7) Einstellungen/Hardware | `GET/POST /api/system/*` (Abschnitt 9) |
| (8) Löschen | `DELETE /api/documents/{id}` (DB + Vektor + Datei) |
| (9) Datei öffnen | `GET /api/documents/{id}/preview` (Inline-Anzeige) + `GET /api/documents/{id}/download` (Original herunterladen) |
| (10) Pfad öffnen | entfällt für Nutzer; optional Admin-Endpoint `GET /api/documents/{id}/location` der den Pfad nur als **Text anzeigt** |

**Office-Vorschau (Feature 5):** Direkt anzeigbare Typen (PDF, Bilder, Text/Markdown) gehen ohne Konvertierung an den Browser. Office-Formate (docx/xlsx/pptx) werden serverseitig per **LibreOffice headless** nach PDF konvertiert; das erzeugte PDF wird unter dem `file_hash` zwischengespeichert (`storage/previews/`), damit nicht bei jedem Öffnen neu konvertiert wird. Preview-Pfad hat also nur zwei Zweige: „direkt" und „erst konvertieren".

**Hinweis zu (9)/(10):** OS-/Dateioperationen in `os_integration.py` kapseln, damit ein optionaler späterer Desktop-Client nachrüstbar bleibt.

---

## 13. Sicherheit & Mehrnutzer

- Passwörter mit `argon2`/`bcrypt` hashen.
- Pro Request prüfen, dass das Dokument dem Nutzer gehört (bzw. Rollen/Sharing-Konzept später).
- **Path-Traversal-Schutz:** niemals nutzergelieferte Pfade direkt verwenden; nur über DB-IDs auf Dateien zugreifen.
- Upload-Limits, MIME-Whitelist.
- Auch lokal keine sensiblen Inhalte in Logs.

---

## 14. Build-Reihenfolge (iterativ – nach diesem Architektur-Setup)

Nicht alles auf einmal. Reihenfolge so, dass jedes Feature lauffähig/testbar ist, bevor das nächste kommt:

1. **Skelett:** FastAPI + SQLite + Auth + ein Nutzer login → „Hello, eingeloggt".
2. **Upload + Speicherung** (Einzeldatei) + DB-Eintrag + simple Liste.
3. **Ordnerstruktur + Löschen + Datei-Download** (Datei/OS-Operationen in `os_integration.py` kapseln).
4. **Tags (2 Slots, Pflicht)** + Tag-Filter in einer simplen Listenansicht.
5. **Ollama anbinden** + Hardware-Erkennung + Einstellungsseite (Tier-Empfehlung).
6. **Ingestion-Pipeline:** Extraktion → Embeddings → Vektor-Index.
7. **Hybride Suche** (erst Keyword, dann semantisch dazuschalten).
8. **Preview** (PDF/Bild/Text zuerst; Office über LibreOffice→PDF + Cache danach).
9. **Ordner-Upload (rekursiv)** + Fortschritts-Streaming.
10. **Auto-Tagging per LLM** + Politur.

> Nach Schritt 3 und nach Schritt 6 jeweils einen kurzen Architektur-Review machen (passt das Datenmodell noch? bleibt die OS-Schicht sauber gekapselt?), bevor weitergebaut wird.

---

## 16. Aktueller Implementierungsstand (alle 10 Schritte abgeschlossen)

**Backend vollständig implementiert** unter `backend/` (Python 3.14, FastAPI, SQLAlchemy 2.0.50+).

| Schritt | Status | Notizen |
|---|---|---|
| 1 Skelett + Auth | ✅ | JWT, argon2, SQLite |
| 2 Upload + Dokumentenliste | ✅ | SHA-256-Duplikatcheck, os_integration.py |
| 3 Preview + Admin-Location | ✅ | inline für PDF/Bild/Text, Admin-Rollenschutz |
| 4 Tags + Ordnerstruktur | ✅ | 2 Pflicht-Slots, `<tag1>/<tag2>/`-Pfad, Tag-Filter |
| 5 Ollama + Hardware | ✅ | Tier low/mid/high, Streaming-Pull, Settings-API |
| 6 Ingestion-Pipeline | ✅ | pypdf/docx/pptx/xlsx/Vision, FTS5, SQLite-Embeddings |
| 7 Hybride Suche | ✅ | FTS5 + Cosinus + RRF, Tag-Filter, 3 Modi |
| 8 Office-Preview | ✅ | LibreOffice headless → PDF-Cache, Preview-Status-Endpoint |
| 9 Ordner-Upload + WebSocket | ✅ | Batch-Upload, Job-Store, WS-Fortschritts-Streaming |
| 10 Auto-Tagging + Politur | ✅ | LLM-Tag-Vorschläge, Re-Index, Pagination, Tier-Fix |

**Wichtige Designentscheidungen (nachträglich):**
- Vektor-Store: SQLite + numpy statt ChromaDB (kein C++-Compiler nötig)
- Mid-Tier-LLM: `llama3.1:8b` (lokal verfügbar), Vision: `llava:7b`
- SQLAlchemy auf `>=2.0.50` (Python 3.14 Kompatibilität)
- Tier-Schwelle: 7,5 GB statt 8 GB VRAM

**Nächster möglicher Schritt:** React-Frontend (Variante B, CLAUDE.md Abschnitt 2)

---

## 15. Entscheidungen & verbleibende offene Punkte

**Entschieden:**
- [x] **Architektur:** Web-App (Variante B) – React + FastAPI.
- [x] **Datei öffnen:** Browser-Vorschau + Download. **Pfad öffnen** entfällt für Nutzer.
- [x] **Tags:** genau zwei, **verpflichtend**.
- [x] **Office-Vorschau:** LibreOffice headless → PDF, mit Caching.
- [x] **Ordnerschema:** nach Tags (Tag1/Tag2), siehe Abschnitt 7.

**Noch offen:**
- [ ] Tag-Quelle: feste, vordefinierte Tag-Liste oder frei wählbare Tags (oder beides)?
- [ ] Deployment: eine zentrale Maschine im LAN – wie viele gleichzeitige Nutzer maximal? (entscheidet später SQLite vs. PostgreSQL)
- [ ] Welche Dateitypen müssen Preview + Extraktion zwingend abdecken? (Mindestens: PDF, Bilder, docx, xlsx, pptx, txt/md?)
- [ ] Rollen/Rechte: Sieht jeder Nutzer nur eigene Dokumente, oder gibt es geteilte/öffentliche Bereiche?
