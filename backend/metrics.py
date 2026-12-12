"""Metrics (PRD module 10): receive FPS, System latency percentiles, and CPU/RAM per process."""
import collections
import statistics


class RateMeter:
    """Events per second over the last `window` seconds (or since `start`, if that is more recent)."""

    def __init__(self, window=5.0, start=None):
        self.window, self.start = window, start
        self._times = collections.deque()

    def tick(self, now):
        self._times.append(now)

    def rate(self, now):
        while self._times and self._times[0] < now - self.window:
            self._times.popleft()
        span = self.window if self.start is None else min(self.window, now - self.start)
        return len(self._times) / span if span > 0 else 0.0


class LatencyStats:
    """p50/p95 of the most recent `keep` System latency samples (ms) reported by browsers."""

    def __init__(self, keep=300):
        self._samples = collections.deque(maxlen=keep)

    def add(self, ms):
        self._samples.append(ms)

    def summary(self):
        n = len(self._samples)
        if n < 2:
            return {"p50": self._samples[0] if n else None, "p95": self._samples[0] if n else None, "n": n}
        cuts = statistics.quantiles(self._samples, n=20, method="inclusive")
        return {"p50": round(cuts[9], 2), "p95": round(cuts[18], 2), "n": n}


class SystemSampler:
    """CPU and RAM of the whole machine, of this process, and of each camera's ffmpeg (psutil).
    psutil's CPU% is measured since the previous call, so call sample() at a steady pace."""

    def __init__(self):
        import psutil
        self._psutil = psutil
        self._procs: dict[int, object] = {}
        psutil.cpu_percent(None)

    def _proc(self, pid):
        if pid not in self._procs:
            self._procs[pid] = self._psutil.Process(pid)
            self._procs[pid].cpu_percent(None)   # first call only starts the measurement
        return self._procs[pid]

    def sample(self, ffmpeg_pids: dict[int, int]) -> dict:
        """ffmpeg_pids: camera id -> pid of its ffmpeg."""
        import os
        memory = self._psutil.virtual_memory()
        rows = [("backend", None, os.getpid())] + [("ffmpeg", cam, pid) for cam, pid in ffmpeg_pids.items()]
        processes = []
        for role, camera, pid in rows:
            try:
                proc = self._proc(pid)
                processes.append({"role": role, "camera": camera, "pid": pid,
                                  "cpu_percent": proc.cpu_percent(None), "rss": proc.memory_info().rss})
            except self._psutil.Error:   # exited between listing and sampling
                self._procs.pop(pid, None)
        live = {pid for _, _, pid in rows}
        for pid in set(self._procs) - live:
            del self._procs[pid]
        return {"cpu_percent": self._psutil.cpu_percent(None), "memory_used": memory.total - memory.available,
                "memory_total": memory.total, "processes": processes}
