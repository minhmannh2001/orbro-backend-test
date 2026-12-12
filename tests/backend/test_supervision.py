"""Supervision wired into the app (issue 07): real ffmpeg, short timings, status through the API."""
import time

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.command import build_command
from backend.supervisor import Timing
from helpers import pattern_command

FAST = Timing(t_startup=2, backoff_min=0.3, backoff_max=1)
DEAD = "rtsp://admin:secret@127.0.0.1:1/cam"   # nothing listens on port 1: ffmpeg fails at once


def command(camera):
    return build_command(camera) if camera.url == DEAD else pattern_command(camera)


def app(db):
    return TestClient(create_app(db, command=command, timing=FAST))


def add(client, url="rtsp://pattern/cam"):
    body = {"name": "c", "url": url, "fps": 15, "width": 320, "height": 180}
    return client.post("/cameras", json=body).json()["id"]


def wait_status(client, camera_id, check, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = client.get(f"/cameras/{camera_id}/status").json()
        if check(status):
            return status
        time.sleep(0.1)
    raise AssertionError(f"status never matched; last: {status}")


def test_camera_nobody_watches_is_connected_with_growing_uptime(tmp_path):
    with app(tmp_path / "c.db") as client:
        cam = add(client)
        assert client.get(f"/cameras/{cam}/status").json()["state"] == "connecting"
        status = wait_status(client, cam, lambda s: s["state"] == "connected" and s["uptime"] >= 1)
        assert status["reconnect_count"] == 0 and status["last_error"] is None
        assert status["since"].endswith("Z")


def test_dead_camera_keeps_retrying_and_its_reconnect_count_survives_a_restart(tmp_path):
    with app(tmp_path / "c.db") as client:
        cam = add(client, DEAD)
        seen = set()
        status = wait_status(client, cam, lambda s: seen.add(s["state"]) or s["reconnect_count"] >= 3)
        assert {"lost", "reconnecting"} <= seen and "connected" not in seen
        assert "Connection refused" in status["last_error"]
        assert "rtsp://admin:***@127.0.0.1:1/cam" in status["last_error"], "URL shown, password masked"
    with app(tmp_path / "c.db") as client:
        assert client.get(f"/cameras/{cam}/status").json()["reconnect_count"] >= 3


def test_incidents_are_recorded_alerted_once_and_pushed_to_the_browser(tmp_path):
    import json
    with app(tmp_path / "c.db") as client:
        with client.websocket_connect("/ws") as ws:
            cam = add(client, DEAD)
            wait_status(client, cam, lambda s: s["reconnect_count"] >= 2)
            pushed = []
            while len([e for e in pushed if e["kind"] == "incident"]) < 2:
                msg = ws.receive()
                if msg.get("text") and (m := json.loads(msg["text"]))["type"] == "event":
                    pushed.append(m)
        stored = client.get("/events", params={"camera_id": cam}).json()["items"][::-1]

    chain = [(e["from_state"], e["to_state"], e["kind"]) for e in stored]
    assert chain[:4] == [("connecting", "lost", "incident"), ("lost", "reconnecting", "recovery"),
                         ("reconnecting", "lost", "incident"), ("lost", "reconnecting", "recovery")]
    incidents = [e for e in stored if e["kind"] == "incident"]
    assert incidents[0]["alert"] == "alert" and all(e["alert"] is None for e in incidents[1:]), "cooldown"
    assert incidents[0]["reason"] == "worker exited"
    assert [e["id"] for e in pushed] == [e["id"] for e in stored[:len(pushed)]], "browser got them in order"
