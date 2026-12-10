"""A browser slower than its cells' FPS must not make the server queue frames: it gets fresh frames,
fewer of them, and the cells' "dropped" counters go up."""
import asyncio
import json
import struct
import time

from fastapi import WebSocketDisconnect

from backend import delivery
from backend.hub import Frame, FrameHub

SEND_SECONDS = 0.3   # each send blocks this long: ~3 messages/s for 4 cells that want 15 fps each


class SlowSocket:
    def __init__(self, commands):
        self.commands, self.frames, self.texts = list(commands), [], []
        self.closed = asyncio.Event()

    async def accept(self):
        pass

    async def receive_json(self):
        if self.commands:
            return self.commands.pop(0)
        await self.closed.wait()
        raise WebSocketDisconnect()

    async def send_bytes(self, data):
        await asyncio.sleep(SEND_SECONDS)
        (n,) = struct.unpack(">H", data[:2])
        header = json.loads(data[2:2 + n])
        self.frames.append((time.time() - header["t_recv"], header["cell"]))  # age of the frame when delivered

    async def send_text(self, text):
        self.texts.append(json.loads(text))


def test_slow_client_gets_fresh_frames_and_drops_are_counted():
    async def scenario():
        hub = FrameHub()
        ws = SlowSocket({"type": "subscribe", "cell": c, "camera": 1, "fps": 15} for c in range(4))

        async def camera():  # 15 fps camera writing to the hub
            frame_id = 0
            while True:
                frame_id += 1
                hub.put(1, Frame(b"\xff\xd8" + b"x" * 30_000 + b"\xff\xd9", frame_id, time.time(), camera_fps=15))
                await asyncio.sleep(1 / 15)

        producer = asyncio.create_task(camera())
        server = asyncio.create_task(delivery.serve(ws, hub, default_fps=10))
        await asyncio.sleep(4)
        ws.closed.set()
        await server
        producer.cancel()
        return ws

    ws = asyncio.run(scenario())
    late = [age for age, _ in ws.frames[len(ws.frames) // 2:]]
    assert late and max(late) < 1.5, f"frames got stale, so they were queued: {late}"
    assert len({cell for _, cell in ws.frames}) == 4, "every cell still gets frames"
    dropped = [sum(c["dropped"] for c in t["cells"].values()) for t in ws.texts if t["type"] == "stats"]
    assert dropped and dropped == sorted(dropped) and dropped[-1] > 50, dropped
