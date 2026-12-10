"""Worker: one ffmpeg process that writes JPEGs to stdout (ADR 0002)."""
import asyncio
import collections
import time

from backend.jpeg import JpegSplitter


class Worker:
    """Runs `args`; calls on_frame(jpeg, frame_id, t_recv) per image and on_exit(code, stderr_tail) once."""

    def __init__(self, args, on_frame, on_exit=lambda code, tail: None):
        self._args, self._on_frame, self._on_exit = args, on_frame, on_exit
        self._proc = None
        self._task = None

    @property
    def pid(self):
        return self._proc.pid if self._proc else None

    async def start(self):
        self._proc = await asyncio.create_subprocess_exec(
            *self._args, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        self._task = asyncio.create_task(self._run())

    async def _run(self):
        tail = collections.deque(maxlen=20)

        async def read_stderr():
            async for line in self._proc.stderr:
                tail.append(line.decode(errors="replace").rstrip())

        stderr_task = asyncio.create_task(read_stderr())
        splitter, frame_id = JpegSplitter(), 0
        while chunk := await self._proc.stdout.read(65536):
            for jpeg in splitter.feed(chunk):
                frame_id += 1
                self._on_frame(jpeg, frame_id, time.time())
        code = await self._proc.wait()
        await stderr_task
        self._on_exit(code, list(tail))

    async def stop(self, timeout=3.0):
        """Ask ffmpeg to quit, kill it if it does not within `timeout`, and wait for on_exit."""
        if self._proc and self._proc.returncode is None:
            self._proc.terminate()
            try:
                await asyncio.wait_for(self._proc.wait(), timeout)
            except asyncio.TimeoutError:
                self._proc.kill()
        if self._task:
            await self._task
