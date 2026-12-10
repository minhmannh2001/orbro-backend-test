"""Fixtures that run the source simulator (MediaMTX + publishers) with Docker Compose.

All ffmpeg/ffprobe calls run inside the publisher container, so the host only needs Docker.
"""
import json
import os
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VIDEO_DIR = ROOT / "data" / "b1_streaming"
CAMERA_COUNT = 4
# Separate project and host ports so tests never collide with a running dev stack.
ENV = {**os.environ, "CAMERA_COUNT": str(CAMERA_COUNT), "RTSP_PORT": "18554", "BACKEND_PORT": "18000",
       "COMPOSE_PROJECT_NAME": "orbro-test"}
BACKEND = "http://localhost:18000"


def compose(*args, check=True, timeout=300):
    return subprocess.run(["docker", "compose", *args], cwd=ROOT, env=ENV, capture_output=True, text=True,
                          check=check, timeout=timeout)


def in_publisher(*cmd, check=False, timeout=60):
    return compose("exec", "-T", "publisher", *cmd, check=check, timeout=timeout)


def probe(path):
    """ffprobe an RTSP path served by MediaMTX. Returns the video stream dict, or None if unavailable."""
    r = in_publisher("ffprobe", "-v", "error", "-rtsp_transport", "tcp", "-select_streams", "v:0",
                     "-show_entries", "stream=codec_name,width,height", "-of", "json",
                     f"rtsp://mediamtx:8554/{path}", timeout=30)
    if r.returncode != 0:
        return None
    streams = json.loads(r.stdout).get("streams", [])
    return streams[0] if streams else None


def wait_for(predicate, timeout, interval=0.5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return False


@pytest.fixture(scope="session")
def simulator():
    if not any(VIDEO_DIR.glob("*.mp4")):
        pytest.skip(f"no videos in {VIDEO_DIR}; unzip Video_BE.zip into data/ first")
    compose("up", "-d", "--build", timeout=900)
    try:
        yield
    finally:
        compose("down", "--volumes", "--remove-orphans", check=False)  # also drops the test camera DB
