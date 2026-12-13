"""Backend in the compose stack (issue 02): a camera registered over HTTP is read from the simulator's RTSP."""
import json
import time
import urllib.error
import urllib.request

from conftest import BACKEND, compose, in_publisher, wait_for
from helpers import jpeg_size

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


WS_CLIENT = """
import asyncio, json, struct, sys
import websockets

async def main():
    async with websockets.connect("ws://localhost:8000/ws") as ws:
        await ws.send(json.dumps({"type": "subscribe", "cell": 0, "camera": int(sys.argv[1])}))
        msg = await asyncio.wait_for(ws.recv(), 30)
        while isinstance(msg, str):  # skip JSON control messages ("cell", "stats")
            msg = await asyncio.wait_for(ws.recv(), 30)
        (n,) = struct.unpack(">H", msg[:2])
        print(json.dumps({**json.loads(msg[2:2 + n]), "jpeg_starts_with_soi": msg[2 + n:2 + n + 2] == b"\\xff\\xd8"}))

asyncio.run(main())
"""


def test_websocket_delivers_frames_through_the_real_server(simulator):
    assert wait_for(lambda: http("GET", "/docs")[0] == 200, timeout=60), "backend did not come up"
    camera_id = json.loads(http("POST", "/cameras", CAMERA)[1])["id"]
    r = compose("exec", "-T", "backend", "python", "-c", WS_CLIENT, str(camera_id), check=False, timeout=60)
    assert r.returncode == 0, r.stderr[-500:]
    header = json.loads(r.stdout)
    assert header["cell"] == 0 and header["camera"] == camera_id and header["jpeg_starts_with_soi"]


def status(camera_id):
    code, body = http("GET", f"/cameras/{camera_id}/status")
    return json.loads(body) if code == 200 else {}


def test_stopped_source_is_lost_then_retried_with_backoff_and_recovers(simulator):
    """Issue 07: camctl stops cam02's publisher; the backend notices, retries with growing backoff,
    and is connected again within (current backoff + T_startup) of the source coming back."""
    assert wait_for(lambda: http("GET", "/docs")[0] == 200, timeout=60), "backend did not come up"
    camera_id = json.loads(http("POST", "/cameras", {**CAMERA, "url": "rtsp://mediamtx:8554/cam02"})[1])["id"]
    assert wait_for(lambda: status(camera_id).get("state") == "connected", timeout=30)
    try:
        assert in_publisher("camctl", "stop", "cam02").returncode == 0
        seen, retries_at = [], []

        def watch(until_count):
            s = status(camera_id)
            if s and (not seen or seen[-1] != s["state"]):
                seen.append(s["state"])
                if s["state"] == "reconnecting":
                    retries_at.append(time.monotonic())
            return s.get("reconnect_count", 0) >= until_count

        assert wait_for(lambda: watch(3), timeout=40, interval=0.1), seen
        assert seen[:3] == ["connected", "lost", "reconnecting"], seen
        gaps = [b - a for a, b in zip(retries_at, retries_at[1:])]
        assert gaps == sorted(gaps), f"backoff grows: {gaps}"
    finally:
        in_publisher("camctl", "start", "cam02")
    back = time.monotonic()
    assert wait_for(lambda: status(camera_id).get("state") == "connected", timeout=8 * 1.2 + 10 + 3, interval=0.2)
    print(f"connected again {time.monotonic() - back:.1f} s after the source came back; states {seen}")
    http("DELETE", f"/cameras/{camera_id}")


def test_system_describes_the_container_and_why_gpu_is_not_measured(simulator):
    """Issue 09: in Docker on the dev machine there is no GPU to measure, and the UI must say why."""
    assert wait_for(lambda: http("GET", "/docs")[0] == 200, timeout=60), "backend did not come up"
    assert wait_for(lambda: json.loads(http("GET", "/system")[1]).get("metrics"), timeout=5)
    system = json.loads(http("GET", "/system")[1])
    caps = system["capabilities"]
    assert caps["in_container"] is True and caps["os"] == "Linux"
    assert caps["arch"] in ("aarch64", "x86_64")
    assert caps["ffmpeg"]["mjpeg_encoder"] and caps["ffmpeg"]["hwaccels"]
    assert caps["gpu"]["meter"] == "none" and caps["gpu"]["reason"]
    assert system["decode"]["active"] == "cpu"
    assert system["metrics"]["system"]["gpu"]["percent"] is None
    print(f"arch={caps['arch']} cpus={caps['cpu_count']} hwaccels={caps['ffmpeg']['hwaccels']} gpu: {caps['gpu']['reason']}")


def test_smoke_script_passes(simulator):
    """Issue 11: the one-command smoke test passes against the stack."""
    import subprocess
    from conftest import ENV, ROOT
    assert wait_for(lambda: http("GET", "/docs")[0] == 200, timeout=60), "backend did not come up"
    r = subprocess.run(["python3", "scripts/smoke.py"], cwd=ROOT, env={**ENV, "BACKEND": BACKEND},
                       capture_output=True, text=True, timeout=300)
    print(r.stdout)
    assert r.returncode == 0, r.stdout + r.stderr


def test_register_script_adds_each_camera_once(simulator):
    """Issue 12: bulk registration is idempotent (a second run adds nothing)."""
    import subprocess
    from conftest import ENV, ROOT
    assert wait_for(lambda: http("GET", "/docs")[0] == 200, timeout=60), "backend did not come up"
    for c in json.loads(http("GET", "/cameras")[1]):   # start from no cameras: earlier tests leave some
        http("DELETE", f"/cameras/{c['id']}")
    run = lambda: subprocess.run(["python3", "scripts/register.py", "6"], cwd=ROOT, env={**ENV, "BACKEND": BACKEND},
                                 capture_output=True, text=True, timeout=60)
    first, second = run(), run()
    urls = [c["url"] for c in json.loads(http("GET", "/cameras")[1])]
    try:
        assert second.stdout.strip() == "0 added, 6 already registered", second.stdout + second.stderr
        assert sorted(u for u in urls if u.endswith(tuple(f"cam{i:02d}" for i in range(1, 7)))) == \
            [f"rtsp://mediamtx:8554/cam{i:02d}" for i in range(1, 7)]
        assert len(urls) == len(set(urls))
    finally:
        for c in json.loads(http("GET", "/cameras")[1]):
            http("DELETE", f"/cameras/{c['id']}")
