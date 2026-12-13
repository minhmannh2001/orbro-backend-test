"""Fake viewer for the benchmark: one WebSocket that watches every camera, like a browser tab with N cells.

Runs inside a container of the backend image (which has `websockets`), started by scripts/bench.py:
    python - ws://backend:8000/ws <camera ids comma-separated> <seconds> <cell fps>
Prints one JSON line: delivered FPS per camera, System latency p50/p95 (receive time - t_recv,
so without the browser's decode and draw), frames received and frames dropped by the server.
"""
import asyncio
import json
import statistics
import struct
import sys
import time

import websockets


async def main(url, cameras, seconds, fps):
    counts, latencies, dropped = {c: 0 for c in cameras}, [], {}
    async with websockets.connect(url, max_size=None) as ws:
        for cell, camera in enumerate(cameras):
            await ws.send(json.dumps({"type": "subscribe", "cell": cell, "camera": camera, "fps": fps}))
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            try:
                msg = await asyncio.wait_for(ws.recv(), left)
            except asyncio.TimeoutError:
                break
            if isinstance(msg, str):
                m = json.loads(msg)
                if m["type"] == "stats":
                    dropped = {cell: s["dropped"] for cell, s in m["cells"].items()}
                continue
            (n,) = struct.unpack(">H", msg[:2])
            header = json.loads(msg[2:2 + n])
            counts[header["camera"]] += 1
            latencies.append((time.time() - header["t_recv"]) * 1000)
    cuts = statistics.quantiles(latencies, n=20, method="inclusive") if len(latencies) > 1 else [None] * 19
    print(json.dumps({"cameras": {str(c): {"fps": round(k / seconds, 2)} for c, k in counts.items()},
                      "latency_ms": {"p50": cuts[9] and round(cuts[9], 1), "p95": cuts[18] and round(cuts[18], 1)},
                      "frames": len(latencies), "dropped": sum(dropped.values())}))


if __name__ == "__main__":
    url, ids, seconds, fps = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
    asyncio.run(main(url, [int(i) for i in ids.split(",")], seconds, fps))
