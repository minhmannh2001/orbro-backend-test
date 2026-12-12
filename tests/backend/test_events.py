"""Events API (issue 08): every supervisor transition is stored; /events filters and pages them."""
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app

CAMERA = {"name": "Cổng", "url": "rtsp://mediamtx:8554/cam01", "fps": 15, "width": 640, "height": 360}


class FakeWorker:
    def __init__(self, args, on_frame, on_exit=None):
        pass

    async def start(self):
        pass

    async def stop(self):
        pass


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(tmp_path / "c.db", worker_class=FakeWorker)) as c:
        yield c


def test_config_change_is_recorded_as_config_without_alert(api):
    cam = api.post("/cameras", json=CAMERA).json()["id"]
    api.patch(f"/cameras/{cam}", json={"fps": 5})
    items = api.get("/events", params={"camera_id": cam}).json()["items"]
    assert items[0] | {"at": None, "id": None} == {
        "id": None, "camera_id": cam, "camera_name": "Cổng", "from_state": "connecting", "to_state": "connecting",
        "kind": "config", "reason": "configuration changed", "alert": None, "at": None}
    assert items[0]["at"].endswith("Z")


def test_disable_and_enable_are_toggles(api):
    cam = api.post("/cameras", json=CAMERA).json()["id"]
    api.patch(f"/cameras/{cam}", json={"enabled": False})
    api.patch(f"/cameras/{cam}", json={"enabled": True})
    items = api.get("/events").json()["items"]
    assert [(e["to_state"], e["kind"]) for e in items] == [("connecting", "toggle"), ("disabled", "toggle")]


def test_events_filter_by_camera_and_time_and_page(api):
    a, b = (api.post("/cameras", json=CAMERA).json()["id"] for _ in range(2))
    for fps in (5, 6, 7):
        api.patch(f"/cameras/{a}", json={"fps": fps})
    api.patch(f"/cameras/{b}", json={"fps": 5})

    page = api.get("/events", params={"camera_id": a, "limit": 2}).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    rest = api.get("/events", params={"camera_id": a, "limit": 2, "offset": 2}).json()["items"]
    assert len(rest) == 1 and rest[0]["id"] < page["items"][-1]["id"]       # newest first
    every = api.get("/events").json()["items"]
    middle = every[1]["at"]
    assert all(e["at"] <= middle for e in api.get("/events", params={"until": middle}).json()["items"])
    assert api.get("/events", params={"since": "2999-01-01T00:00:00Z"}).json() == {"total": 0, "items": []}
    assert api.get("/events", params={"limit": 0}).status_code == 422


def test_deleting_a_camera_keeps_its_events(api):
    cam = api.post("/cameras", json=CAMERA).json()["id"]
    api.patch(f"/cameras/{cam}", json={"fps": 5})
    api.delete(f"/cameras/{cam}")
    assert api.get("/events", params={"camera_id": cam}).json()["total"] == 1
