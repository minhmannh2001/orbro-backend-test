"""Delivery (issues 03, 06): one WebSocket per browser tab carries the latest JPEG of every subscribed cell,
each cell at its own FPS."""
import json
import struct
import time

from helpers import decode, jpeg_size, next_frame


def camera(client, fps=10, width=320, height=180):
    body = {"name": "c", "url": "rtsp://x/y", "fps": fps, "width": width, "height": height}
    return client.post("/cameras", json=body).json()["id"]


def collect(ws, seconds):
    """All messages for `seconds`: (frames as (header, jpeg), JSON messages)."""
    frames, texts, end = [], [], time.monotonic() + seconds
    while time.monotonic() < end:
        msg = ws.receive()
        if msg.get("bytes") is not None:
            frames.append(decode(msg["bytes"]))
        elif msg.get("text") is not None:
            texts.append(json.loads(msg["text"]))
    return frames, texts


def test_subscribed_cell_receives_the_camera_frames(client):
    cam = camera(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam})
        header, jpeg = next_frame(ws)

    assert header["cell"] == 0 and header["camera"] == cam
    assert header["frame_id"] >= 1
    assert header["t_sent"] >= header["t_recv"]
    assert jpeg_size(jpeg) == (320, 180)


def receive(ws, count):
    return [next_frame(ws) for _ in range(count)]


def test_each_cell_gets_frames_of_its_own_camera(client):
    small, big = camera(client, width=320, height=180), camera(client, width=640, height=360)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": small})
        ws.send_json({"type": "subscribe", "cell": 3, "camera": big})
        messages = receive(ws, 20)

    by_cell = {}
    for header, jpeg in messages:
        by_cell.setdefault(header["cell"], set()).add((header["camera"], jpeg_size(jpeg)))
    assert by_cell == {0: {(small, (320, 180))}, 3: {(big, (640, 360))}}


def test_a_cell_never_gets_the_same_frame_twice(client):
    cam = camera(client, fps=5)  # slower than delivery (10 fps): most ticks have nothing new
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam})
        ids = [header["frame_id"] for header, _ in receive(ws, 10)]
    assert ids == sorted(set(ids)), ids


def test_delivery_rate_is_capped_below_a_faster_camera(client):
    cam = camera(client, fps=25)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam})
        receive(ws, 1)
        start = time.monotonic()
        receive(ws, 20)
        rate = 20 / (time.monotonic() - start)
    assert 7 <= rate <= 11, rate  # cells default to 10 fps


def test_unsubscribed_cell_stops_receiving_while_others_continue(client):
    cam = camera(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam})
        ws.send_json({"type": "subscribe", "cell": 1, "camera": cam})
        receive(ws, 4)
        ws.send_json({"type": "unsubscribe", "cell": 0})
        receive(ws, 3)  # may still hold frames sent before the server read the unsubscribe
        cells = [header["cell"] for header, _ in receive(ws, 10)]
    assert set(cells) == {1}, cells


def test_two_cells_on_one_camera_each_get_their_own_fps(client):
    from helpers import ffmpeg_children
    cam = camera(client, fps=15)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam, "fps": 5})
        ws.send_json({"type": "subscribe", "cell": 1, "camera": cam, "fps": 25})
        next_frame(ws), next_frame(ws)
        frames, texts = collect(ws, 3)

    rate = {c: sum(h["cell"] == c for h, _ in frames) / 3 for c in (0, 1)}
    assert 4 <= rate[0] <= 6 and 13 <= rate[1] <= 16, rate
    assert len(ffmpeg_children()) == 1, "both cells share the camera's single ffmpeg"


def test_cell_is_told_its_requested_and_effective_fps(client):
    cam = camera(client, fps=15)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 1, "camera": cam, "fps": 25})
        _, texts = collect(ws, 2)
    assert {"type": "cell", "cell": 1, "requested": 25, "effective": 15} in texts, texts


def test_set_fps_applies_without_restarting_ffmpeg_or_pausing_the_picture(client):
    from helpers import ffmpeg_children
    cam = camera(client, fps=15)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam, "fps": 25})
        next_frame(ws)
        pids = ffmpeg_children()
        before, _ = collect(ws, 1.5)
        ws.send_json({"type": "set_fps", "cell": 0, "fps": 5})
        after, texts = collect(ws, 2)
        ws.send_json({"type": "set_fps", "cell": 0, "fps": 25})
        collect(ws, 0.5)
        ws.send_json({"type": "set_fps", "cell": 0, "fps": 30})  # effective stays 15, only the request changes
        _, texts2 = collect(ws, 1)
        assert ffmpeg_children() == pids and len(pids) == 1, "same ffmpeg process before and after"
    assert len(before) / 1.5 > 12 and 2 * 2 <= len(after) <= 6 * 2, (len(before), len(after))
    times = [h["t_sent"] for h, _ in before + after]
    assert max(b - a for a, b in zip(times, times[1:])) < 0.5, "no pause when the FPS changes"
    assert {"type": "cell", "cell": 0, "requested": 5, "effective": 5} in texts
    assert {"type": "cell", "cell": 0, "requested": 30, "effective": 15} in texts2


def test_watched_cameras_status_is_pushed_every_second(client):
    cam = camera(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam})
        next_frame(ws)
        _, texts = collect(ws, 2.2)
    statuses = [t["cameras"][str(cam)] for t in texts if t["type"] == "status"]
    assert len(statuses) >= 2
    assert statuses[-1]["state"] == "connected" and statuses[-1]["uptime"] > statuses[0]["uptime"]


def test_browser_latency_reports_feed_the_metrics_pushed_every_second(client):
    cam = camera(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam})
        next_frame(ws)
        for ms in (40, 50, 60):
            ws.send_json({"type": "latency", "camera": cam, "ms": ms})
        _, texts = collect(ws, 2.2)
    metrics = [t for t in texts if t["type"] == "metrics"]
    assert len(metrics) >= 2
    last = metrics[-1]
    assert last["cameras"][str(cam)]["latency"] == {"p50": 50, "p95": 59, "n": 3}
    assert last["system"]["memory_total"] > 0


def test_browser_can_report_a_second_of_latency_samples_at_once(client):
    cam = camera(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "latency", "camera": cam, "ms": [10, 20, 30, 40, 50]})
        _, texts = collect(ws, 1.5)
    assert [t for t in texts if t["type"] == "metrics"][-1]["cameras"][str(cam)]["latency"]["n"] == 5
