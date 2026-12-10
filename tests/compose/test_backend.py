"""Backend in the compose stack (issue 02): a camera registered over HTTP is read from the simulator's RTSP."""
import json
import time
import urllib.error
import urllib.request

from conftest import BACKEND, compose, wait_for
from jpeg_tools import jpeg_size

CAMERA = {"name": "cam01", "url": "rtsp://mediamtx:8554/cam01", "fps": 15, "width": 640, "height": 360}


def http(method, path, body=None):
    req = urllib.request.Request(BACKEND + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, ConnectionError):
        return None, b""


def snapshot(camera_id, timeout=30):
    result = {}
    ok = wait_for(lambda: result.update(r=http("GET", f"/cameras/{camera_id}/snapshot.jpg")) or result["r"][0] == 200,
                  timeout=timeout)
    assert ok, f"no snapshot for camera {camera_id}: {result['r']}"
    return result["r"][1]


def test_rtsp_camera_snapshots_are_live_jpegs_and_survive_a_backend_restart(simulator):
    assert wait_for(lambda: http("GET", "/docs")[0] == 200, timeout=60), "backend did not come up"
    status, body = http("POST", "/cameras", CAMERA)
    assert status == 201
    camera_id = json.loads(body)["id"]

    first = snapshot(camera_id)
    time.sleep(1)
    second = snapshot(camera_id)
    assert jpeg_size(first) == jpeg_size(second) == (640, 360)
    assert first != second

    compose("restart", "backend")
    assert jpeg_size(snapshot(camera_id)) == (640, 360)


RUN_BUILT_COMMAND = """
import subprocess
from backend.command import build_command
from backend.registry import Camera
args = build_command(Camera(1, "x", "rtsp://mediamtx:8554/cam01", 15, 640, 360))
args[args.index("-f"):args.index("-f")] = ["-frames:v", "30"]
r = subprocess.run(args, capture_output=True)
print(r.stderr.decode())
"""


def test_built_command_decodes_the_simulator_stream_without_warnings(simulator):
    r = compose("exec", "-T", "backend", "python", "-c", RUN_BUILT_COMMAND, timeout=60)
    assert r.stdout.strip() == "", r.stdout
