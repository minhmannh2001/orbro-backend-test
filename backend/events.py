"""Event Store + Alerts (PRD module 9)."""
import collections


class AlertGate:
    """Decides whether an incident becomes an alert: "alert", "grouped" (shown together with others), or None.

    Per camera: at most one alert per `cooldown` seconds, so a flapping camera does not flood the UI.
    Whole system: at most `burst` separate alerts per `window` seconds; beyond that they are grouped,
    e.g. when the RTSP server goes down and every camera fails at once.
    """

    def __init__(self, cooldown=60.0, burst=3, window=10.0):
        self.cooldown, self.burst, self.window = cooldown, burst, window
        self._last: dict[int, float] = {}
        self._recent = collections.deque()

    def decide(self, camera_id, now):
        last = self._last.get(camera_id)
        if last is not None and now - last < self.cooldown:
            return None
        self._last[camera_id] = now
        while self._recent and self._recent[0] <= now - self.window:
            self._recent.popleft()
        if len(self._recent) >= self.burst:
            return "grouped"
        self._recent.append(now)
        return "alert"


class EventStore:
    """Every camera state change, in SQLite (same file as the cameras, no foreign key: events outlive their camera).
    The newest events are also kept in memory, so each WebSocket can cheaply ask "anything after id N?"."""

    COLUMNS = "id, camera_id, camera_name, from_state, to_state, kind, reason, alert, at"

    def __init__(self, db_path, keep=200):
        import sqlite3
        self._db = sqlite3.connect(db_path, check_same_thread=False)
        self._db.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, camera_id INTEGER NOT NULL, camera_name TEXT NOT NULL,
            from_state TEXT NOT NULL, to_state TEXT NOT NULL, kind TEXT NOT NULL, reason TEXT NOT NULL,
            alert TEXT, at TEXT NOT NULL)""")
        self._db.execute("CREATE INDEX IF NOT EXISTS events_camera_at ON events (camera_id, at)")
        self._db.commit()
        self.recent = collections.deque(maxlen=keep)

    @staticmethod
    def utc(dt) -> str:
        """One text format for stored and queried times, so they compare correctly as strings."""
        import datetime
        return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

    def add(self, camera_id, camera_name, from_state, to_state, kind, reason, alert=None) -> dict:
        import datetime
        at = self.utc(datetime.datetime.now(datetime.timezone.utc))
        cur = self._db.execute(
            "INSERT INTO events (camera_id, camera_name, from_state, to_state, kind, reason, alert, at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (camera_id, camera_name, from_state, to_state, kind, reason, alert, at))
        self._db.commit()
        event = dict(zip(self.COLUMNS.split(", "),
                         (cur.lastrowid, camera_id, camera_name, from_state, to_state, kind, reason, alert, at)))
        self.recent.append(event)
        return event

    def after(self, event_id) -> list[dict]:
        return [e for e in self.recent if e["id"] > event_id]

    @property
    def last_id(self) -> int:
        return self.recent[-1]["id"] if self.recent else 0

    def query(self, camera_id=None, since=None, until=None, limit=50, offset=0) -> dict:
        where, args = [], []
        for clause, value in (("camera_id = ?", camera_id), ("at >= ?", since), ("at <= ?", until)):
            if value is not None:
                where.append(clause)
                args.append(value)
        sql_where = f" WHERE {' AND '.join(where)}" if where else ""
        total = self._db.execute(f"SELECT COUNT(*) FROM events{sql_where}", args).fetchone()[0]
        rows = self._db.execute(f"SELECT {self.COLUMNS} FROM events{sql_where} ORDER BY id DESC LIMIT ? OFFSET ?",
                                (*args, limit, offset))
        return {"total": total, "items": [dict(zip(self.COLUMNS.split(", "), row)) for row in rows]}

    def close(self):
        self._db.close()
