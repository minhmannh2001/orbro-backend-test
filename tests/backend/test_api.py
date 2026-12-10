"""Behaviour of the backend HTTP API (issue 02): register a camera, then read its latest frame.

The app runs its real Worker and ffmpeg, but cameras read ffmpeg's lavfi `testsrc` instead of RTSP,
so these tests need ffmpeg on the host and no Docker.
"""
import os
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from jpeg_tools import jpeg_size


def pattern_command(camera):
    """Same output side as the real command, but the input is a synthetic 30 fps test pattern."""
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-re", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30",
            "-vf", f"fps={camera.fps},scale={camera.width}:{camera.height}", "-c:v", "mjpeg", "-q:v", "5",
            "-f", "image2pipe", "-"]


CAMERA = {"name": "Cổng chính", "url": "rtsp://mediamtx:8554/cam01", "fps": 10, "width": 640, "height": 360}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "cameras.db", command=pattern_command)) as c:
        yield c


def snapshot(client, camera_id, timeout=10):
    """Poll until the camera has produced its first frame."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = client.get(f"/cameras/{camera_id}/snapshot.jpg")
        if r.status_code == 200:
            return r
        time.sleep(0.1)
    raise AssertionError(f"no frame for camera {camera_id} within {timeout} s (last: {r.status_code})")


def test_registered_camera_serves_a_jpeg_at_its_resolution(client):
    r = client.post("/cameras", json=CAMERA)
    assert r.status_code == 201
    camera_id = r.json()["id"]

    snap = snapshot(client, camera_id)
    assert snap.headers["content-type"] == "image/jpeg"
    assert jpeg_size(snap.content) == (640, 360)


def test_two_snapshots_a_second_apart_are_different_frames(client):
    camera_id = client.post("/cameras", json=CAMERA).json()["id"]
    first = snapshot(client, camera_id).content
    time.sleep(1)
    second = snapshot(client, camera_id).content
    assert first != second
    assert jpeg_size(second) == (640, 360)


def test_camera_survives_restart_and_its_worker_starts_again(tmp_path):
    db = tmp_path / "cameras.db"
    with TestClient(create_app(db, command=pattern_command)) as c:
        camera_id = c.post("/cameras", json=CAMERA).json()["id"]
        snapshot(c, camera_id)

    with TestClient(create_app(db, command=pattern_command)) as c:
        assert jpeg_size(snapshot(c, camera_id).content) == (640, 360)


def ffmpeg_children():
    """ffmpeg processes started by this test process (TestClient runs the app in-process)."""
    r = subprocess.run(["pgrep", "-P", str(os.getpid()), "ffmpeg"], capture_output=True, text=True)
    return r.stdout.split()


def test_shutdown_leaves_no_ffmpeg_child_running(tmp_path):
    with TestClient(create_app(tmp_path / "cameras.db", command=pattern_command)) as c:
        for _ in range(3):
            snapshot(c, c.post("/cameras", json=CAMERA).json()["id"])
        assert len(ffmpeg_children()) == 3
    assert ffmpeg_children() == []
