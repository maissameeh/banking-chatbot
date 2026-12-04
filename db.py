from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(os.getenv("DATA_DIR", Path(__file__).parent / "data"))
UPLOADS = DATA / "uploads"
DATA.mkdir(parents=True, exist_ok=True)
UPLOADS.mkdir(parents=True, exist_ok=True)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect():
    conn = sqlite3.connect(DATA / "bank.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS applications (
            id TEXT PRIMARY KEY,          -- also the LangGraph thread_id
            status TEXT, lang TEXT,
            answers TEXT,                 -- JSON: {"loan_amount": 5000, ...}
            reference TEXT,               -- set after submission
            created_at TEXT, updated_at TEXT);
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, application_id TEXT, role TEXT, text TEXT, at TEXT);
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY, application_id TEXT, type TEXT, filename TEXT, content_type TEXT, size INTEGER,
            sha256 TEXT, stored_as TEXT, ai_reading TEXT, uploaded_at TEXT, deleted_at TEXT);
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, application_id TEXT, idempotency_key TEXT, ok INTEGER,
            reference TEXT, error TEXT, at TEXT,
            UNIQUE (application_id, idempotency_key));   -- a double click can't send twice
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT, application_id TEXT,
            who TEXT,                     -- customer / guard_agent / extractor_agent / document_agent / system
            what TEXT, details TEXT, at TEXT);
        """)


def save_application(state):
    with connect() as c:
        c.execute("""INSERT INTO applications (id, status, lang, answers, reference, created_at, updated_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?)
                     ON CONFLICT(id) DO UPDATE SET status=excluded.status, lang=excluded.lang, answers=excluded.answers,
                                                   reference=excluded.reference, updated_at=excluded.updated_at""",
                  (state["id"], state["status"], state["lang"], json.dumps(state["values"], ensure_ascii=False),
                   (state.get("submission") or {}).get("reference"), state["created_at"], now()))


def save_message(app_id, role, text):
    with connect() as c:
        c.execute("INSERT INTO messages (application_id, role, text, at) VALUES (?, ?, ?, ?)", (app_id, role, text, now()))


def log(app_id, who, what, details=None):
    """The audit log: who did what, and when."""
    with connect() as c:
        c.execute("INSERT INTO audit_log (application_id, who, what, details, at) VALUES (?, ?, ?, ?, ?)",
                  (app_id, who, what, json.dumps(details or {}, ensure_ascii=False, default=str), now()))


def save_submission(app_id, attempt):
    with connect() as c:
        c.execute("INSERT INTO submissions (application_id, idempotency_key, ok, reference, error, at) VALUES (?, ?, ?, ?, ?, ?)",
                  (app_id, attempt["key"], int(attempt["ok"]), attempt.get("reference"), attempt.get("error"), attempt["at"]))


# Uploaded files

MAX_SIZE = 10 * 1024 * 1024
FILE_STARTS = {b"%PDF-": ("application/pdf", ".pdf"), b"\xff\xd8\xff": ("image/jpeg", ".jpg"), b"\x89PNG\r\n\x1a\n": ("image/png", ".png")}
DANGEROUS_PDF = (b"/JavaScript", b"/JS ", b"/JS(", b"/Launch", b"/EmbeddedFile")


class BadFile(ValueError):
    def __init__(self, ar, en):
        super().__init__(en)
        self.ar, self.en = ar, en


def save_file(app_id, doc_type, filename, data: bytes):
    """Checks the file by its content (not its name), stores it privately, and returns its record."""
    if not data:
        raise BadFile("الملف فارغ.", "The file is empty.")
    if len(data) > MAX_SIZE:
        raise BadFile("حجم الملف أكبر من 10 ميغابايت.", "The file is larger than 10 MB.")
    kind = next((v for start, v in FILE_STARTS.items() if data.startswith(start)), None)
    if kind is None:
        raise BadFile("نوع الملف غير مدعوم. ارفع ملف PDF أو صورة JPG أو PNG.", "Unsupported file type. Upload a PDF, JPG or PNG.")
    if kind[0] == "application/pdf" and any(x in data for x in DANGEROUS_PDF):
        raise BadFile("هذا الملف يحتوي على محتوى نشط ولا يمكن قبوله.", "This PDF contains active content and can't be accepted.")
    stored_as = uuid.uuid4().hex + kind[1]
    (UPLOADS / stored_as).write_bytes(data)
    os.chmod(UPLOADS / stored_as, 0o600)
    doc = {"id": uuid.uuid4().hex[:12], "type": doc_type, "filename": Path(filename or "document").name[:120],
           "content_type": kind[0], "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "stored_as": stored_as, "at": now()}
    with connect() as c:
        c.execute("""INSERT INTO documents (id, application_id, type, filename, content_type, size, sha256, stored_as, uploaded_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                  (doc["id"], app_id, doc_type, doc["filename"], doc["content_type"], doc["size"], doc["sha256"], stored_as, doc["at"]))
    return doc


def read_file(doc):
    return (UPLOADS / doc["stored_as"]).read_bytes()


def delete_file(doc):
    (UPLOADS / doc["stored_as"]).unlink(missing_ok=True)
    with connect() as c:
        c.execute("UPDATE documents SET deleted_at = ? WHERE id = ?", (now(), doc["id"]))


def save_ai_reading(doc_id, reading):
    with connect() as c:
        c.execute("UPDATE documents SET ai_reading = ? WHERE id = ?", (json.dumps(reading, ensure_ascii=False), doc_id))


create_tables()
