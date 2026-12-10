"""Delivery: one WebSocket per browser tab, carrying the latest JPEG of every subscribed cell.

Browser -> server (JSON): {"type": "subscribe", "cell": 0, "camera": 1} | {"type": "unsubscribe", "cell": 0}
Server -> browser (binary): uint16 big-endian header length, JSON header
{cell, camera, frame_id, t_recv, t_sent}, then the JPEG bytes.
"""
import asyncio
import json
import struct
import time

from fastapi import WebSocket, WebSocketDisconnect

from backend.hub import FrameHub


def frame_message(cell, camera, frame, t_sent):
    header = json.dumps({"cell": cell, "camera": camera, "frame_id": frame.frame_id,
                         "t_recv": frame.t_recv, "t_sent": t_sent}).encode()
    return struct.pack(">H", len(header)) + header + frame.jpeg


async def serve(ws: WebSocket, hub: FrameHub, fps: float):
    """Every 1/fps, send each cell the camera's latest frame if it has not been sent to that cell yet.

    Sends are awaited one by one, so a slow browser simply misses frames: nothing queues up.
    """
    await ws.accept()
    cells: dict[int, int] = {}     # cell -> camera id
    sent: dict[int, int] = {}      # cell -> frame_id last sent

    async def send_loop():
        while True:
            for cell, camera in list(cells.items()):
                frame = hub.latest(camera)
                if frame is not None and sent.get(cell) != frame.frame_id:
                    await ws.send_bytes(frame_message(cell, camera, frame, time.time()))
                    sent[cell] = frame.frame_id
            await asyncio.sleep(1 / fps)

    sender = asyncio.create_task(send_loop())
    try:
        while True:
            msg = await ws.receive_json()
            cell = int(msg["cell"])
            sent.pop(cell, None)
            if msg.get("type") == "subscribe":
                cells[cell] = int(msg["camera"])
            elif msg.get("type") == "unsubscribe":
                cells.pop(cell, None)
    except WebSocketDisconnect:
        pass
    finally:
        sender.cancel()
