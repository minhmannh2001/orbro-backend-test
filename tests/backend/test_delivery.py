"""Delivery (issue 03): one WebSocket per browser tab carries the latest JPEG of every subscribed cell."""
import json
import struct

from helpers import jpeg_size


def camera(client, fps=10, width=320, height=180):
    body = {"name": "c", "url": "rtsp://x/y", "fps": fps, "width": width, "height": height}
    return client.post("/cameras", json=body).json()["id"]


def decode(message):
    """Binary frame message: uint16 big-endian header length, JSON header, then the JPEG."""
    (n,) = struct.unpack(">H", message[:2])
    return json.loads(message[2:2 + n]), message[2 + n:]


def test_subscribed_cell_receives_the_camera_frames(client):
    cam = camera(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam})
        header, jpeg = decode(ws.receive_bytes())

    assert header["cell"] == 0 and header["camera"] == cam
    assert header["frame_id"] >= 1
    assert header["t_sent"] >= header["t_recv"]
    assert jpeg_size(jpeg) == (320, 180)


def receive(ws, count):
    return [decode(ws.receive_bytes()) for _ in range(count)]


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
    import time
    cam = camera(client, fps=25)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": cam})
        receive(ws, 1)
        start = time.monotonic()
        receive(ws, 20)
        rate = 20 / (time.monotonic() - start)
    assert 7 <= rate <= 11, rate  # delivery runs at 10 fps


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
