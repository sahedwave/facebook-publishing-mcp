import json
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from uuid import uuid4


class DraftStore:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS drafts (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'draft',
                    result TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create(self, kind: str, payload: dict) -> str:
        draft_id = str(uuid4())
        with self._connect() as db:
            db.execute(
                "INSERT INTO drafts(id, kind, payload) VALUES (?, ?, ?)",
                (draft_id, kind, json.dumps(payload))
            )
        return draft_id

    def get(self, draft_id: str):
        with self._connect() as db:
            row = db.execute(
                "SELECT id, kind, payload, status, result FROM drafts WHERE id=?",
                (draft_id,)
            ).fetchone()
        if not row:
            return None
        return {
            "id": row[0], "kind": row[1], "payload": json.loads(row[2]),
            "status": row[3], "result": json.loads(row[4]) if row[4] else None
        }

    def mark_published(self, draft_id: str, result: dict):
        with self._connect() as db:
            db.execute(
                "UPDATE drafts SET status='published', result=? WHERE id=? AND status='draft'",
                (json.dumps(result), draft_id)
            )
            return db.total_changes > 0
