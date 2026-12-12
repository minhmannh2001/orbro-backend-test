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
    enabled: bool = True


COLUMNS = "id, name, url, fps, width, height, enabled"


def _camera(row) -> Camera:
    *fields, enabled = row
    return Camera(*fields, enabled=bool(enabled))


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

    def create(self, name, url, fps, width, height, enabled=True) -> Camera:
        cur = self._db.execute("INSERT INTO cameras (name, url, fps, width, height, enabled) VALUES (?, ?, ?, ?, ?, ?)",
                               (name, url, fps, width, height, enabled))
        self._db.commit()
        return Camera(cur.lastrowid, name, url, fps, width, height, enabled)

    def get(self, camera_id) -> Camera | None:
        row = self._db.execute(f"SELECT {COLUMNS} FROM cameras WHERE id = ?", (camera_id,)).fetchone()
        return _camera(row) if row else None

    def update(self, camera_id, **changes) -> Camera | None:
        """Change some fields; returns the updated camera, or None if it does not exist."""
        if changes:
            columns = ", ".join(f"{name} = ?" for name in changes)  # names come from the API model, not the user
            self._db.execute(f"UPDATE cameras SET {columns}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                             (*changes.values(), camera_id))
            self._db.commit()
        return self.get(camera_id)

    def delete(self, camera_id) -> bool:
        deleted = self._db.execute("DELETE FROM cameras WHERE id = ?", (camera_id,)).rowcount
        self._db.commit()
        return deleted > 0

    def list(self) -> list[Camera]:
        rows = self._db.execute(f"SELECT {COLUMNS} FROM cameras ORDER BY id")
        return [_camera(row) for row in rows]

    def count_reconnect(self, camera_id):
        self._db.execute("UPDATE cameras SET reconnect_count = reconnect_count + 1 WHERE id = ?", (camera_id,))
        self._db.commit()

    def reconnect_count(self, camera_id) -> int:
        row = self._db.execute("SELECT reconnect_count FROM cameras WHERE id = ?", (camera_id,)).fetchone()
        return row[0] if row else 0

    def close(self):
        self._db.close()
