# Implementierungs-Prompt – Schritt 1: Skelett (FastAPI + SQLite + Auth)

> An Claude Code geben, **nachdem** `CLAUDE.md` im Projekt-Root liegt. Dieser Schritt baut nur das Fundament. Bewusst **kein** Upload, **keine** Dokumente, **kein** Ollama, **kein** Frontend-Framework – das kommt in späteren Schritten.

---

## Kontext

Lies zuerst `CLAUDE.md` im Projekt-Root. Wir folgen **Variante B** (FastAPI-Backend + später React-Frontend), Offline-First, Mehrnutzer. Dies ist **Schritt 1 von 10** aus der Build-Reihenfolge (Abschnitt 14): das Backend-Skelett mit Authentifizierung.

## Ziel dieses Schritts

Ein lauffähiges FastAPI-Backend mit SQLite und funktionierender Nutzer-Authentifizierung. Verifizierbar über die automatische Swagger-UI (`/docs`) – ohne dass schon ein Frontend existiert.

## Genauer Scope (nur das, nicht mehr)

1. **Projektstruktur** anlegen gemäß `CLAUDE.md` Abschnitt 6 – aber nur die für Auth nötigen Teile:
   ```
   backend/
     app/
       main.py
       config.py
       db/
         database.py        # Engine, Session, init_db()
         models.py          # nur User-Modell für jetzt
       services/
         auth.py            # Hashing, Token, Login-Logik
       api/
         auth.py            # Router: register, login, logout, me
         deps.py            # get_current_user Dependency
     requirements.txt
     .env.example
     README.md
   ```

2. **Konfiguration** (`config.py`): Pydantic-Settings, gelesen aus `.env`. Mindestens: `DATABASE_URL` (default SQLite-Datei `storage/app.db`), `SECRET_KEY`, `TOKEN_EXPIRE_MINUTES`, `STORAGE_PATH`. Keine Secrets hart im Code.

3. **Datenbank** (`db/`): SQLAlchemy (2.x, async **oder** sync – wähle eine Variante und bleibe konsistent) + SQLite. `User`-Tabelle exakt nach `CLAUDE.md` Abschnitt 5: `id, username (unique), password_hash, role, created_at`. `init_db()` legt die Tabellen beim Start an, falls nicht vorhanden.

4. **Auth-Service** (`services/auth.py`):
   - Passwort-Hashing mit **argon2** (`argon2-cffi` oder `passlib[argon2]`).
   - Token-Erzeugung/-Verifikation als **JWT** (`python-jose` o. ä.), signiert mit `SECRET_KEY`.
   - Helfer: `hash_password`, `verify_password`, `create_access_token`, `decode_token`.

5. **Auth-API** (`api/auth.py`):
   - `POST /api/auth/register` – legt Nutzer an (für jetzt offen; später admin-beschränkt). Username eindeutig, sonst 409.
   - `POST /api/auth/login` – prüft Credentials, gibt Token zurück (Bearer). Bei Fehler 401.
   - `POST /api/auth/logout` – für tokenbasiert reicht clientseitiges Verwerfen; Endpoint als No-op/200 mit Hinweis (oder simple Token-Denylist im Speicher – knapp halten).
   - `GET /api/auth/me` – geschützt, gibt den aktuellen Nutzer zurück.

6. **Dependency** (`api/deps.py`): `get_current_user` liest den Bearer-Token, validiert ihn, lädt den Nutzer aus der DB, sonst 401.

7. **App-Einstieg** (`main.py`): FastAPI-Instanz, CORS für lokale Entwicklung (localhost), Router einhängen, `init_db()` beim Startup, ein ungeschützter `GET /api/health` → `{"status":"ok"}`.

8. **requirements.txt** mit gepinnten Hauptversionen.

9. **README.md**: wie installieren (venv, `pip install -r requirements.txt`), `.env` aus `.env.example` erstellen, Server starten (`uvicorn app.main:app --reload`), und wie man Auth über `/docs` testet.

## Bewusst NICHT in diesem Schritt

- Kein Datei-Upload, keine `documents`-Tabelle, keine Tags.
- Kein Ollama, keine Embeddings, keine Hardware-Erkennung.
- Kein React/Frontend (Login-UI kommt, wenn es etwas anzuzeigen gibt).
- Keine PostgreSQL-Migration (SQLite genügt jetzt).

## Sicherheit (schon jetzt beachten)

- Passwörter niemals im Klartext speichern oder loggen.
- Generische Fehlermeldung bei Login-Fehler (nicht verraten, ob Username oder Passwort falsch war).
- `SECRET_KEY` aus `.env`, mit Hinweis im README, einen echten zufälligen Wert zu setzen.

## Abnahmekriterien (so prüfe ich den Erfolg)

1. `uvicorn app.main:app --reload` startet ohne Fehler; `storage/app.db` wird angelegt.
2. `GET /api/health` liefert `{"status":"ok"}`.
3. Über `/docs`: `register` legt einen Nutzer an; erneutes Anlegen desselben Usernamens → 409.
4. `login` mit korrekten Daten liefert ein Token; mit falschen → 401.
5. `GET /api/auth/me` **ohne** Token → 401; **mit** gültigem Token → Nutzerdaten (ohne `password_hash`).
6. Datei `README.md` erklärt Setup und Test vollständig.

## Hinweise

- Halte die Struktur so, dass Schritt 2 (Upload + `documents`-Tabelle) ohne Umbau andocken kann.
- Wenn eine Designentscheidung offen ist (z. B. sync vs. async SQLAlchemy), triff eine vernünftige Wahl, **dokumentiere sie kurz** im README und mach weiter – nicht blockieren.
- Am Ende: kurze Zusammenfassung, was gebaut wurde, und welche offene Annahme du getroffen hast.
