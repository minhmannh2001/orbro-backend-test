"""Delivery: one WebSocket per browser tab, carrying the latest JPEG of every subscribed cell at the cell's FPS.

Browser -> server (JSON):
  {"type": "subscribe", "cell": 0, "camera": 1, "fps": 10}   fps optional
  {"type": "set_fps", "cell": 0, "fps": 25}                  hot: the worker is not touched
  {"type": "unsubscribe", "cell": 0}
  {"type": "latency", "camera": 1, "ms": [42, 40]}           System latency (t_display - t_recv) of drawn frames
Server -> browser:
  binary: uint16 big-endian header length, JSON header {cell, camera, frame_id, t_recv, t_sent}, then the JPEG
  JSON {"type": "cell", "cell", "requested", "effective"}    whenever a cell's requested or effective FPS changes
  JSON {"type": "stats", "cells": {cell: {"sent", "dropped"}}} every second
  JSON {"type": "status", "cameras": {camera: {"state", "since", "uptime", ...}}} every second, watched cameras only
  JSON {"type": "metrics", "system", "processes", "cameras"} every second (same as GET /system's "metrics")
  JSON {"type": "event", ...}  each camera state change from the moment the socket opened (same as GET /events)
"""
import asyncio
import json
import struct
import time

from fastapi import WebSocket, WebSocketDisconnect

from backend.hub import FrameHub
from backend.pacer import CellPacer

TICK = 0.01  # ponytail: fixed 100 Hz scan of all cells; schedule by next due time if many tabs x 32 cells costs too much


def frame_message(cell, camera, frame, t_sent):
    header = json.dumps({"cell": cell, "camera": camera, "frame_id": frame.frame_id,
                         "t_recv": frame.t_recv, "t_sent": t_sent}).encode()
    return struct.pack(">H", len(header)) + header + frame.jpeg


def _fps(value) -> float:
    return min(max(float(value), 0.1), 60.0)


async def serve(ws: WebSocket, hub: FrameHub, default_fps: float, status=lambda camera_id: None,
                metrics=lambda: None, on_latency=lambda camera_id, ms: None, events=None):
    """Each cell has its own pacer and at most one message waiting to be sent. If the browser is slower than
    the cells' FPS, a newer frame replaces the waiting one and the cell's "dropped" count goes up, so memory
    never grows with a slow client."""
    await ws.accept()
    cells: dict[int, tuple[int, CellPacer]] = {}   # cell -> (camera id, pacer)
    pending: dict[int, bytes] = {}                 # cell -> frame message waiting to be sent (at most one)
    notes: dict[object, str] = {}                  # small JSON messages waiting to be sent, newest per key
    reported: dict[int, tuple] = {}                # cell -> (requested, effective) last told to the browser
    stats: dict[int, dict] = {}                    # cell -> {"sent", "dropped"}
    wake = asyncio.Event()
    seen_event = events.last_id if events else 0

    async def tick_loop():
        nonlocal seen_event
        next_stats = time.monotonic() + 1
        while True:
            now = time.monotonic()
            if events and events.last_id > seen_event:
                for event in events.after(seen_event):
                    notes[("event", event["id"])] = json.dumps({"type": "event", **event})
                seen_event = events.last_id
                wake.set()
            for cell, (camera, pacer) in list(cells.items()):
                frame = hub.latest(camera)
                if frame is None:
                    continue
                fps = (pacer.requested_fps, pacer.effective(frame))
                if reported.get(cell) != fps:
                    reported[cell] = fps
                    notes[cell] = json.dumps({"type": "cell", "cell": cell, "requested": fps[0], "effective": fps[1]})
                if pacer.take(now, frame):
                    if cell in pending:
                        stats[cell]["dropped"] += 1
                    pending[cell] = frame_message(cell, camera, frame, time.time())
                wake.set()
            if now >= next_stats:
                next_stats = now + 1
                notes["stats"] = json.dumps({"type": "stats", "cells": stats})
                watched = {camera for camera, _ in cells.values()}
                notes["status"] = json.dumps({"type": "status", "cameras": {
                    camera: s for camera in watched if (s := status(camera)) is not None}})
                if snapshot := metrics():
                    notes["metrics"] = json.dumps({"type": "metrics", **snapshot})
                wake.set()
            await asyncio.sleep(TICK)

    async def write_loop():
        while True:
            await wake.wait()
            wake.clear()
            while notes or pending:
                if notes:
                    await ws.send_text(notes.pop(next(iter(notes))))
                else:
                    cell = next(iter(pending))
                    message = pending.pop(cell)
                    await ws.send_bytes(message)
                    if cell in stats:
                        stats[cell]["sent"] += 1

    def forget(cell):
        cells.pop(cell, None), pending.pop(cell, None), reported.pop(cell, None), stats.pop(cell, None)

    tasks = [asyncio.create_task(tick_loop()), asyncio.create_task(write_loop())]
    try:
        while True:
            msg = await ws.receive_json()
            try:
                if msg.get("type") == "latency":
                    samples = msg["ms"] if isinstance(msg["ms"], list) else [msg["ms"]]
                    for ms in samples[:200]:   # one second of a cell at most; more is a broken client
                        on_latency(int(msg["camera"]), float(ms))
                    continue
                cell, kind = int(msg["cell"]), msg.get("type")
                if kind == "subscribe":
                    forget(cell)
                    cells[cell] = (int(msg["camera"]), CellPacer(_fps(msg.get("fps", default_fps))))
                    stats[cell] = {"sent": 0, "dropped": 0}
                elif kind == "set_fps" and cell in cells:
                    cells[cell][1].requested_fps = _fps(msg["fps"])
                elif kind == "unsubscribe":
                    forget(cell)
            except (KeyError, TypeError, ValueError):
                pass  # a malformed command from the browser is ignored, not fatal
    except WebSocketDisconnect:
        pass
    finally:
        for task in tasks:
            task.cancel()
