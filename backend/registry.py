"""Camera Registry: the desired cameras, stored in SQLite."""
import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Camera:
    id: int
    name: str
    url: str
    fps: int
    width: int
    height: int


class Registry:
    def __init__(self, db_path):
        self._db = sqlite3.connect(db_path, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("""CREATE TABLE IF NOT EXISTS cameras (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, url TEXT NOT NULL, fps INTEGER NOT NULL,
            width INTEGER NOT NULL, height INTEGER NOT NULL, enabled INTEGER NOT NULL DEFAULT 1,
            reconnect_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        self._db.commit()

    def create(self, name, url, fps, width, height) -> Camera:
        cur = self._db.execute("INSERT INTO cameras (name, url, fps, width, height) VALUES (?, ?, ?, ?, ?)",
                               (name, url, fps, width, height))
        self._db.commit()
        return Camera(cur.lastrowid, name, url, fps, width, height)

    def list(self) -> list[Camera]:
        rows = self._db.execute("SELECT id, name, url, fps, width, height FROM cameras ORDER BY id")
        return [Camera(*row) for row in rows]

    def close(self):
        self._db.close()
