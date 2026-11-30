"""SQLite metadata and query telemetry for the single-user workspace."""
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from app.core.config import DATA_DIR, DB_PATH, OLLAMA_MODEL


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connection():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db
    finally:
        db.close()


def init_db():
    with connection() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY, filename TEXT NOT NULL, title TEXT NOT NULL,
                sha256 TEXT UNIQUE NOT NULL, pages INTEGER NOT NULL,
                status TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS chunks (
                id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                chunk_index INTEGER NOT NULL, section_title TEXT, page_number INTEGER, text TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS conversations (id TEXT PRIMARY KEY, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id),
                role TEXT NOT NULL, content TEXT NOT NULL, citations_json TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY, kind TEXT NOT NULL, label TEXT NOT NULL, latency_ms REAL, created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS chunks_document_idx ON chunks(document_id, chunk_index);
            CREATE INDEX IF NOT EXISTS messages_conversation_idx ON messages(conversation_id, created_at);
        """)


def add_document(filename, sha, pages, chunks, title=None):
    doc_id = str(uuid.uuid4())
    with connection() as db:
        db.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?)", (
            doc_id, filename, title or filename.rsplit(".", 1)[0], sha, pages, "lexical", now()))
        db.executemany("INSERT INTO chunks VALUES (?,?,?,?,?,?)", (
            (str(uuid.uuid4()), doc_id, i, row.get("section"), row.get("page"), row["text"])
            for i, row in enumerate(chunks)))
    return doc_id


def set_index_status(doc_id, status):
    with connection() as db:
        db.execute("UPDATE documents SET status=? WHERE id=?", (status, doc_id))


def documents():
    with connection() as db:
        return [dict(row) for row in db.execute("""
            SELECT d.*, (SELECT COUNT(*) FROM chunks c WHERE c.document_id=d.id) AS chunk_count
            FROM documents d ORDER BY created_at DESC""")]


def get_document(doc_id):
    with connection() as db:
        row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        return dict(row) if row else None


def duplicate(sha):
    with connection() as db:
        return db.execute("SELECT 1 FROM documents WHERE sha256=?", (sha,)).fetchone() is not None


def delete_document(doc_id):
    with connection() as db:
        db.execute("DELETE FROM chunks WHERE document_id=?", (doc_id,))
        return db.execute("DELETE FROM documents WHERE id=?", (doc_id,)).rowcount


def all_chunks(ids=None, limit=None):
    if ids == []:
        return []
    query = "SELECT c.*, d.title FROM chunks c JOIN documents d ON d.id=c.document_id"
    params = []
    if ids:
        query += " WHERE c.document_id IN (" + ",".join("?" for _ in ids) + ")"
        params.extend(ids)
    query += " ORDER BY c.document_id, c.chunk_index"
    if limit is not None:
        query += " LIMIT ?"
        params.append(limit)
    with connection() as db:
        return [dict(row) for row in db.execute(query, params)]


def get_settings():
    settings = {"ollama_model": OLLAMA_MODEL, "chunk_size": 900, "chunk_overlap": 150,
                "retrieval_top_k": 6, "reranking": False, "temperature": 0.2, "context_length": 4096}
    with connection() as db:
        for row in db.execute("SELECT key,value FROM settings"):
            if row["key"] in settings:
                settings[row["key"]] = json.loads(row["value"])
    return settings


def save_settings(values):
    with connection() as db:
        db.executemany("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       [(key, json.dumps(value)) for key, value in values.items()])
    return get_settings()


def conversation_exists(conversation_id):
    with connection() as db:
        return db.execute("SELECT 1 FROM conversations WHERE id=?", (conversation_id,)).fetchone() is not None


def save_turn(conversation_id, question, answer, citations):
    with connection() as db:
        if not conversation_id:
            conversation_id = str(uuid.uuid4())
            db.execute("INSERT INTO conversations VALUES (?,?)", (conversation_id, now()))
        db.executemany("INSERT INTO messages VALUES (?,?,?,?,?,?)", [
            (str(uuid.uuid4()), conversation_id, "user", question, "[]", now()),
            (str(uuid.uuid4()), conversation_id, "assistant", answer, json.dumps(citations), now())])
    return conversation_id


def conversation_messages(conversation_id):
    with connection() as db:
        rows = db.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY rowid", (conversation_id,))
        return [{**dict(row), "citations": json.loads(row["citations_json"])} for row in rows]


def recent_conversations(limit=20):
    with connection() as db:
        return [dict(row) for row in db.execute("""
            SELECT c.*, (SELECT content FROM messages WHERE conversation_id=c.id AND role='user'
                ORDER BY rowid LIMIT 1) AS preview,
                (SELECT MAX(created_at) FROM messages WHERE conversation_id=c.id) AS updated_at
            FROM conversations c ORDER BY COALESCE(updated_at,c.created_at) DESC LIMIT ?""", (limit,))]


def log_activity(kind, label, latency_ms=None):
    with connection() as db:
        db.execute("INSERT INTO activity(kind,label,latency_ms,created_at) VALUES(?,?,?,?)",
                   (kind, label[:180], latency_ms, now()))


def analytics():
    with connection() as db:
        counts = dict(db.execute("""SELECT
            (SELECT COUNT(*) FROM documents) AS documents,
            (SELECT COUNT(DISTINCT document_id) FROM chunks) AS indexed_documents,
            (SELECT COUNT(*) FROM chunks) AS chunks,
            (SELECT COUNT(*) FROM messages WHERE role='user') AS total_questions,
            (SELECT ROUND(AVG(latency_ms),2) FROM activity WHERE kind IN ('ask','search','compare'))
            AS average_query_latency_ms""").fetchone())
        counts["recent_activity"] = [dict(row) for row in db.execute(
            "SELECT kind,label,latency_ms,created_at FROM activity ORDER BY id DESC LIMIT 12")]
    return counts
