"""Camera CRUD (issue 04): the Registry stores the desired cameras; the app starts, stops and restarts
workers to match. A fake Worker records what the app asked for, so no ffmpeg runs here."""
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from helpers import ffmpeg_children, snapshot

CAMERA = {"name": "Cổng", "url": "rtsp://mediamtx:8554/cam01", "fps": 15, "width": 640, "height": 360}


class FakeWorker:
    log = None  # set per test: list of (event, args)

    def __init__(self, args, on_frame):
        self.args = args

    async def start(self):
        FakeWorker.log.append(("start", self.args))

    async def stop(self):
        FakeWorker.log.append(("stop", self.args))


@pytest.fixture
def api(tmp_path):
    FakeWorker.log = []
    with TestClient(create_app(tmp_path / "cameras.db", worker_class=FakeWorker)) as c:
        yield c


def events():
    """What happened to workers since the last call, as (event, fps filter) pairs."""
    out = [(event, args[args.index("-vf") + 1].split(",")[0]) for event, args in FakeWorker.log]
    FakeWorker.log.clear()
    return out


def test_renaming_a_camera_keeps_its_worker_running(api):
    cam = api.post("/cameras", json=CAMERA).json()
    events()

    r = api.patch(f"/cameras/{cam['id']}", json={"name": "Cổng sau"})
    assert r.status_code == 200
    assert r.json()["name"] == "Cổng sau"
    assert r.json()["worker_restarted"] is False
    assert events() == []


@pytest.mark.parametrize("change", [{"fps": 5}, {"width": 320, "height": 180}, {"url": "rtsp://mediamtx:8554/cam02"}])
def test_changing_what_ffmpeg_reads_or_produces_restarts_the_worker(api, change):
    cam = api.post("/cameras", json=CAMERA).json()
    events()

    r = api.patch(f"/cameras/{cam['id']}", json=change)
    assert r.json()["worker_restarted"] is True
    assert {k: r.json()[k] for k in change} == change
    new_fps = f"fps={change.get('fps', 15)}"
    assert events() == [("stop", "fps=15"), ("start", new_fps)]


def test_get_returns_one_camera_and_unknown_ids_are_404(api):
    cam = api.post("/cameras", json=CAMERA).json()
    assert api.get(f"/cameras/{cam['id']}").json() == cam
    assert api.get("/cameras/999").status_code == 404
    assert api.patch("/cameras/999", json={"name": "x"}).status_code == 404
    assert api.delete("/cameras/999").status_code == 404


def test_delete_stops_the_worker_and_forgets_the_camera(api):
    cam = api.post("/cameras", json=CAMERA).json()
    events()

    assert api.delete(f"/cameras/{cam['id']}").status_code == 204
    assert events() == [("stop", "fps=15")]
    assert api.get(f"/cameras/{cam['id']}").status_code == 404
    assert api.get("/cameras").json() == []


def test_disabling_stops_the_worker_and_enabling_starts_it_again(api):
    cam = api.post("/cameras", json=CAMERA).json()
    assert cam["enabled"] is True
    events()

    r = api.patch(f"/cameras/{cam['id']}", json={"enabled": False})
    assert r.json()["enabled"] is False
    assert events() == [("stop", "fps=15")]

    api.patch(f"/cameras/{cam['id']}", json={"fps": 5})  # disabled: nothing to restart
    assert events() == []

    r = api.patch(f"/cameras/{cam['id']}", json={"enabled": True})
    assert r.json()["enabled"] is True
    assert events() == [("start", "fps=5")]


def test_disabled_camera_is_not_started_when_the_backend_starts(tmp_path):
    FakeWorker.log = []
    db = tmp_path / "cameras.db"
    with TestClient(create_app(db, worker_class=FakeWorker)) as c:
        c.post("/cameras", json={**CAMERA, "enabled": False})
        c.post("/cameras", json={**CAMERA, "fps": 10})
    events()

    with TestClient(create_app(db, worker_class=FakeWorker)):
        assert events() == [("start", "fps=10")]


@pytest.mark.parametrize("bad, field, words", [
    ({"url": "http://mediamtx:8554/cam01"}, "url", "rtsp"),
    ({"url": "rtsp://"}, "url", "host"),
    ({"fps": 0}, "fps", "greater than or equal to 1"),
    ({"fps": 61}, "fps", "less than or equal to 60"),
    ({"width": 641}, "width", "even"),
    ({"height": 16}, "height", "greater than or equal to 32"),
    ({"name": ""}, "name", "at least 1 character"),
])
def test_invalid_camera_is_rejected_with_a_clear_message(api, bad, field, words):
    for r in (api.post("/cameras", json={**CAMERA, **bad}),
              api.patch(f"/cameras/{api.post('/cameras', json=CAMERA).json()['id']}", json=bad)):
        assert r.status_code == 422
        errors = r.json()["detail"]
        assert errors[0]["loc"][-1] == field, errors
        assert words in errors[0]["msg"], errors
    assert all(c["name"] == CAMERA["name"] for c in api.get("/cameras").json()), "nothing invalid was stored"


def test_rtsp_password_never_appears_in_responses_or_logs(api, caplog):
    caplog.set_level("DEBUG")
    secret_url = "rtsp://admin:s3cr3t-pw@10.0.0.5:554/stream1"
    responses = [api.post("/cameras", json={**CAMERA, "url": secret_url})]
    cam_id = responses[0].json()["id"]
    responses += [api.get(f"/cameras/{cam_id}"), api.get("/cameras"),
                  api.patch(f"/cameras/{cam_id}", json={"name": "x"}),
                  api.patch(f"/cameras/{cam_id}", json={"url": secret_url.replace("stream1", "stream2")}),
                  api.post("/cameras", json={**CAMERA, "url": secret_url.replace("rtsp", "http")})]  # 422 echoes input by default

    for r in responses:
        assert "s3cr3t-pw" not in r.text, (r.request.method, r.request.url, r.text)
    assert responses[1].json()["url"] == "rtsp://admin:***@10.0.0.5:554/stream1"
    assert "s3cr3t-pw" not in caplog.text
    assert any("s3cr3t-pw" in arg for _, args in FakeWorker.log for arg in args), "ffmpeg still gets the real URL"


# --- With the real Worker and ffmpeg (test pattern input) ---

def frame_rate(client, camera_id, frames=8):
    """Frames per second reaching a WebSocket cell, measured from the frames' t_recv."""
    import json, struct
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "subscribe", "cell": 0, "camera": camera_id})
        times = []
        for _ in range(frames + 2):
            msg = ws.receive_bytes()
            (n,) = struct.unpack(">H", msg[:2])
            times.append(json.loads(msg[2:2 + n])["t_recv"])
    times = times[2:]  # skip frames that may predate the change
    return (len(times) - 1) / (times[-1] - times[0])


def test_lowering_camera_fps_slows_the_live_frames(client):
    cam = client.post("/cameras", json={**CAMERA, "fps": 15}).json()
    assert frame_rate(client, cam["id"]) > 8  # capped by delivery at 10

    assert client.patch(f"/cameras/{cam['id']}", json={"fps": 5}).json()["worker_restarted"] is True
    assert 4 <= frame_rate(client, cam["id"]) <= 6


def test_deleted_camera_leaves_no_ffmpeg_running(client):
    keep, gone = (client.post("/cameras", json=CAMERA).json()["id"] for _ in range(2))
    snapshot(client, keep), snapshot(client, gone)
    assert len(ffmpeg_children()) == 2

    client.delete(f"/cameras/{gone}")
    assert len(ffmpeg_children()) == 1
    assert client.get(f"/cameras/{gone}/snapshot.jpg").status_code == 404


def test_api_docs_offer_all_five_camera_operations(api):
    paths = api.get("/openapi.json").json()["paths"]
    ops = {(m.upper(), p) for p, item in paths.items() for m in item}
    assert {("POST", "/cameras"), ("GET", "/cameras"), ("GET", "/cameras/{camera_id}"),
            ("PATCH", "/cameras/{camera_id}"), ("DELETE", "/cameras/{camera_id}")} <= ops
    assert api.get("/docs").status_code == 200
