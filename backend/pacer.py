"""CellPacer: the FPS limiter of one cell. Pure logic; the caller passes the time in."""
from backend.hub import Frame


class CellPacer:
    def __init__(self, requested_fps: float):
        self.requested_fps = requested_fps
        self._next_due = 0.0
        self._last_frame_id = None

    def effective(self, frame: Frame) -> float:
        """Effective cell FPS = min(requested, camera FPS, source FPS); unknown values are ignored."""
        return min(f for f in (self.requested_fps, frame.camera_fps, frame.source_fps) if f)

    def take(self, now: float, frame: Frame) -> bool:
        """True if this cell should be sent `frame` now. Call on every tick with the camera's latest frame."""
        if frame.frame_id == self._last_frame_id or now < self._next_due:
            return False
        interval = 1 / self.effective(frame)
        # Keep the average rate exact while keeping up; after a pause (no new frame) start a fresh beat
        # instead of sending a burst to catch up.
        self._next_due = self._next_due + interval if now - self._next_due < interval else now + interval
        self._last_frame_id = frame.frame_id
        return True
