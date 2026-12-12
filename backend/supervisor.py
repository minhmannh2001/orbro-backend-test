"""Camera Supervisor core: a pure state machine per camera (PRD module 7).

handle(event, now) -> actions. Events: "frame", "tick", "exit", "config", "disable", "enable".
Actions for the async shell: "start", "kill", "reconnect" (count it), "incident" (for alerts, #08).
"""
import random
from dataclasses import dataclass
from enum import StrEnum


class State(StrEnum):
    CONNECTING = "connecting"
    CONNECTED = "connected"
    LOST = "lost"
    RECONNECTING = "reconnecting"
    DISABLED = "disabled"


@dataclass(frozen=True)
class Timing:
    t_startup: float = 15   # > longest GOP in the test videos (fall2.mp4: 10.4 s) + RTSP connect (~2 s)
    t_run_min: float = 3
    t_run_frames: float = 5
    backoff_min: float = 1
    backoff_max: float = 30
    jitter: float = 0.2
    stable: float = 30


class Supervisor:
    def __init__(self, fps, timing=Timing(), now=0.0, rng=random.random):
        self.fps, self.timing, self._rng = fps, timing, rng
        self.state, self.since, self.reason = State.CONNECTING, now, "started"
        self._last_frame = now
        self.backoff = timing.backoff_min   # the wait before the next retry
        self._retry_at = None

    def uptime(self, now):
        return now - self.since if self.state == State.CONNECTED else 0.0

    def _to(self, state, now, reason):
        self.state, self.since, self.reason = state, now, reason

    def _incident(self, now, reason):
        if self.state == State.RECONNECTING:   # the retry failed: wait longer next time
            self.backoff = min(self.backoff * 2, self.timing.backoff_max)
        jitter = 1 + self.timing.jitter * (2 * self._rng() - 1)
        self._retry_at = now + self.backoff * jitter
        self._to(State.LOST, now, reason)
        return ["kill", "incident"]

    def t_run(self):
        return max(self.timing.t_run_min, self.timing.t_run_frames / self.fps)

    def handle(self, event, now, fps=None):
        """Apply one event at monotonic time `now`; returns the actions the shell must carry out."""
        if event == "disable":
            if self.state == State.DISABLED:
                return []
            self._to(State.DISABLED, now, "disabled")
            return ["kill"]
        if self.state == State.DISABLED:
            if event == "enable":
                self._start(now, "enabled")
                return ["start"]
            if event == "config" and fps:
                self.fps = fps
            return []
        if event == "config":   # not an incident: no reconnect counted, no alert, but uptime starts over
            self.fps = fps or self.fps
            self._start(now, "configuration changed")
            return ["kill", "start"]

        if event == "frame":
            self._last_frame = now
        if self.state in (State.CONNECTING, State.RECONNECTING):
            if event == "frame":
                self._to(State.CONNECTED, now, "first frame")
            elif event == "exit":
                return self._incident(now, "worker exited")
            elif event == "tick" and now - self.since > self.timing.t_startup:
                return self._incident(now, f"no first frame within {self.timing.t_startup:g} s")
        elif self.state == State.CONNECTED:
            if event == "exit":
                return self._incident(now, "worker exited")
            if event == "tick" and now - self._last_frame > self.t_run():
                return self._incident(now, f"no frame for {now - self._last_frame:.1f} s")
            if event == "tick" and now - self.since >= self.timing.stable:
                self.backoff = self.timing.backoff_min   # stable again: the next incident starts from the minimum
        elif self.state == State.LOST and event == "tick" and now >= self._retry_at:
            self._to(State.RECONNECTING, now, f"retry after {self._retry_at - self.since:.1f} s backoff")
            return ["start", "reconnect"]
        return []

    def _start(self, now, reason):
        self._to(State.CONNECTING, now, reason)
        self._last_frame = now
