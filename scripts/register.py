#!/usr/bin/env python3
"""Register the simulator's cameras cam01..camNN with the running backend (issue 12). Standard library only.

    CAMERA_COUNT=32 docker compose up -d    # simulator publishes 32 paths
    python3 scripts/register.py 32          # BACKEND=http://localhost:8000 by default

A camera whose URL is already registered is skipped, so running it again changes nothing.
"""
import json
import os
import sys
import urllib.request

BACKEND = os.environ.get("BACKEND", "http://localhost:8000")
CAMERA = {"fps": int(os.environ.get("FPS", 15)), "width": 640, "height": 360}


def http(method, path, body=None):
    req = urllib.request.Request(BACKEND + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read() or "null")


def main(count):
    existing = {cam["url"] for cam in http("GET", "/cameras")}
    added = 0
    for i in range(1, count + 1):
        url = f"rtsp://mediamtx:8554/cam{i:02d}"
        if url not in existing:
            http("POST", "/cameras", {"name": f"cam{i:02d}", "url": url, **CAMERA})
            added += 1
    print(f"{added} added, {count - added} already registered")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
