from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from app.config import settings

# Synchrones SQLAlchemy gewählt (sync), da FastAPI + SQLite synchron einfacher
# und für diesen Use-Case ausreichend ist. Async kann in einem späteren Schritt
# nachgerüstet werden, wenn PostgreSQL eingeführt wird.
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},  # nötig für SQLite mit mehreren Threads
)

# WAL-Modus aktivieren: bessere Lese-/Schreib-Parallelität bei SQLite
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    """Legt alle Tabellen an, falls noch nicht vorhanden."""
    import app.db.models  # noqa: F401 – sicherstellen, dass Modelle registriert sind

    from pathlib import Path
    storage = Path(settings.storage_path)
    storage.mkdir(parents=True, exist_ok=True)

    Base.metadata.create_all(bind=engine)
    _init_fts_and_embeddings()


def _init_fts_and_embeddings() -> None:
    """Legt FTS5-Tabelle und Embeddings-Tabelle an (raw SQL, nicht via ORM)."""
    with engine.connect() as conn:
        # FTS5 Volltextindex über Dokument-Text und Dateiname
        conn.execute(__import__("sqlalchemy").text("""
            CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts
            USING fts5(
                document_id UNINDEXED,
                filename,
                content,
                tokenize='unicode61'
            )
        """))
        # Embeddings: ein Eintrag pro Chunk
        conn.execute(__import__("sqlalchemy").text("""
            CREATE TABLE IF NOT EXISTS embeddings (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                chunk_index INTEGER NOT NULL,
                chunk_text  TEXT    NOT NULL,
                vector_json TEXT    NOT NULL,  -- JSON-Array der Floats
                UNIQUE(document_id, chunk_index)
            )
        """))
        conn.commit()


def get_db():
    """FastAPI-Dependency: liefert eine DB-Session und schließt sie danach."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
