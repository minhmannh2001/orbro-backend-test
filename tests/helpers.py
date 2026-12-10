"""Helpers shared by the test suites."""
import json
import os
import struct
import subprocess
import time


def jpeg_size(data):
    """(width, height) from the JPEG's SOF marker."""
    assert data[:2] == b"\xff\xd8", "not a JPEG"
    i = 2
    while i < len(data):
        marker, length = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
        if 0xC0 <= marker <= 0xC2:
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        i += 2 + length
    raise AssertionError("no SOF marker")


def pattern_command(camera):
    """Same output side as the real command, but the input is ffmpeg's synthetic 30 fps test pattern."""
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-re", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30",
            "-vf", f"fps={camera.fps},scale={camera.width}:{camera.height}", "-c:v", "mjpeg", "-q:v", "5",
            "-f", "image2pipe", "-"]


def snapshot(client, camera_id, timeout=10):
    """Poll until the camera has produced its first frame."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = client.get(f"/cameras/{camera_id}/snapshot.jpg")
        if r.status_code == 200:
            return r
        time.sleep(0.1)
    raise AssertionError(f"no frame for camera {camera_id} within {timeout} s (last: {r.status_code})")


def ffmpeg_children():
    """ffmpeg processes started by this test process (TestClient runs the app in-process)."""
    r = subprocess.run(["pgrep", "-P", str(os.getpid()), "ffmpeg"], capture_output=True, text=True)
    return r.stdout.split()


def decode(message):
    """Binary frame message: uint16 big-endian header length, JSON header, then the JPEG."""
    (n,) = struct.unpack(">H", message[:2])
    return json.loads(message[2:2 + n]), message[2 + n:]


def next_frame(ws):
    """The next binary frame message, skipping JSON control messages."""
    while True:
        msg = ws.receive()
        if msg.get("bytes") is not None:
            return decode(msg["bytes"])
