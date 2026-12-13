"""GET /system (issues 09 + 10): Capabilities, decode profile, and live metrics, with real ffmpeg."""
import time

from fastapi.testclient import TestClient

from backend.app import create_app
from helpers import pattern_command, snapshot


def add(client, fps=15):
    body = {"name": "c", "url": "rtsp://x/y", "fps": fps, "width": 320, "height": 180}
    return client.post("/cameras", json=body).json()["id"]


def test_system_shows_every_ffmpeg_with_its_cpu_and_memory_and_receive_fps(tmp_path):
    with TestClient(create_app(tmp_path / "c.db", command=pattern_command)) as client:
        a, b = add(client), add(client, fps=5)
        snapshot(client, a), snapshot(client, b)
        time.sleep(3)
        system = client.get("/system").json()

    assert system["decode"] == {"requested": "cpu", "active": "cpu", "reason": None}
    assert system["capabilities"]["ffmpeg"]["mjpeg_encoder"] is True
    m = system["metrics"]
    assert 0 <= m["system"]["cpu_percent"] <= 100 * system["capabilities"]["cpu_count"]
    assert 0 < m["system"]["memory_used"] < m["system"]["memory_total"]
    assert m["system"]["gpu"] == {"percent": None, "reason": system["capabilities"]["gpu"]["reason"]}
    ffmpeg = {p["camera"]: p for p in m["processes"] if p["role"] == "ffmpeg"}
    assert set(ffmpeg) == {a, b}
    assert all(p["cpu_percent"] > 0 and p["rss"] > 1_000_000 for p in ffmpeg.values()), ffmpeg
    assert any(p["role"] == "backend" for p in m["processes"])
    assert 13 <= m["cameras"][str(a)]["fps_in"] <= 16 and 4 <= m["cameras"][str(b)]["fps_in"] <= 6, m["cameras"]


def test_unavailable_decode_profile_falls_back_to_cpu_and_says_why(tmp_path):
    with TestClient(create_app(tmp_path / "c.db", command=pattern_command, decode="videotoolbox")) as client:
        decode = client.get("/system").json()["decode"]
    assert decode["requested"] == "videotoolbox" and decode["active"] == "cpu" and "videotoolbox" in decode["reason"]


def test_supervision_timings_come_from_the_environment_and_are_shown(tmp_path, monkeypatch):
    from backend.app import main
    monkeypatch.setenv("CAMERA_DB", str(tmp_path / "c.db"))
    monkeypatch.setenv("T_STARTUP", "20")
    monkeypatch.setenv("BACKOFF_MAX", "60")
    with TestClient(main()) as client:
        timing = client.get("/system").json()["timing"]
    assert timing["t_startup"] == 20 and timing["backoff_max"] == 60 and timing["t_run_min"] == 3
