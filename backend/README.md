# Cortex DMS – Backend (Schritt 1: Skelett + Auth)

## Setup

### 1. Virtuelle Umgebung erstellen & Abhängigkeiten installieren

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Umgebungsvariablen konfigurieren

```bash
cp .env.example .env
```

Öffne `.env` und setze einen echten `SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Den ausgegebenen Wert in `.env` eintragen:

```
SECRET_KEY=<dein-zufälliger-wert>
```

### 3. Server starten

```bash
# Im backend/-Verzeichnis, mit aktivierter venv:
uvicorn app.main:app --reload
```

Der Server läuft auf `http://localhost:8000`.  
Beim ersten Start wird `storage/app.db` automatisch angelegt.

---

## Auth testen (über Swagger UI)

Öffne `http://localhost:8000/docs` im Browser.

### Ablauf

1. **`POST /api/auth/register`** – Nutzer anlegen  
   ```json
   { "username": "alice", "password": "geheim123" }
   ```
   → 201 + Nutzerdaten (ohne Passwort)

2. **Nochmal registrieren** mit demselben Username → 409 Conflict

3. **`POST /api/auth/login`** – Token holen  
   ```json
   { "username": "alice", "password": "geheim123" }
   ```
   → `{ "access_token": "eyJ...", "token_type": "bearer" }`

4. **Token in Swagger einsetzen:** Rechts oben „Authorize" → `Bearer <token>` eintragen.

5. **`GET /api/auth/me`** – Nutzerdaten abfragen  
   → 200 + `{ "id": 1, "username": "alice", "role": "user" }`  
   → Ohne Token: 401

6. **`GET /api/health`** → `{ "status": "ok" }` (kein Token nötig)

---

## Architektur-Entscheidungen (Schritt 1)

| Entscheidung | Gewählt | Begründung |
|---|---|---|
| SQLAlchemy-Modus | **synchron** | Einfacher für SQLite; async lohnt sich erst mit PostgreSQL unter Last |
| Passwort-Hashing | **argon2-cffi** | Moderner Standard, widerstandsfähig gegen GPU-Angriffe |
| JWT-Bibliothek | **python-jose** | Stabil, gute FastAPI-Integration |
| Token-Speicherung | **Bearer (Header)** | Standardkonform; Cookie-Option later ergänzbar |

---

## Projektstruktur

```
backend/
├── app/
│   ├── main.py          # FastAPI-App, CORS, Startup
│   ├── config.py        # Pydantic-Settings aus .env
│   ├── db/
│   │   ├── database.py  # Engine, Session, init_db()
│   │   └── models.py    # User-Modell
│   ├── services/
│   │   └── auth.py      # Hashing + JWT
│   └── api/
│       ├── deps.py      # get_current_user Dependency
│       └── auth.py      # Router: register, login, logout, me
├── .env.example
├── requirements.txt
└── README.md
```

Schritt 2 (Upload + `documents`-Tabelle) dockt an `app/db/models.py` und `app/services/` an, ohne die Auth-Schicht zu verändern.
