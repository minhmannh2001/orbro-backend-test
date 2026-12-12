#!/usr/bin/env python3
"""End-to-end smoke test against the running compose stack (issue 11). Standard library only.

    docker compose up -d --build
    python3 scripts/smoke.py            # BACKEND=http://localhost:8000 by default

Registers a camera, breaks its source with camctl, watches it recover, changes its FPS, deletes it.
Prints PASS/FAIL per step and how long incident detection took. Exit code 0 only if every step passes.
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

BACKEND = os.environ.get("BACKEND", "http://localhost:8000")
PATH = os.environ.get("SMOKE_PATH", "cam02")          # simulator path to break and restore
T_RUN, TICK = 3.0, 0.5                                # backend defaults; detection must take at most T_RUN + TICK


def http(method, path, body=None):
    req = urllib.request.Request(BACKEND + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read() or "null")
    except urllib.error.HTTPError as e:
        return e.code, None


def status(camera_id):
    return http("GET", f"/cameras/{camera_id}/status")[1] or {}


def wait(predicate, timeout, interval=0.1):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if value := predicate():
            return value
        time.sleep(interval)
    return None


def camctl(action):
    subprocess.run(["docker", "compose", "exec", "-T", "publisher", "camctl", action, PATH], check=True,
                   capture_output=True)


def events(camera_id):
    return http("GET", f"/events?camera_id={camera_id}&limit=500")[1]["items"][::-1]   # oldest first


results = []


def step(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}{f'  ({detail})' if detail else ''}", flush=True)
    return ok


def main():
    code, cam = http("POST", "/cameras", {"name": f"smoke-{PATH}", "url": f"rtsp://mediamtx:8554/{PATH}",
                                          "fps": 15, "width": 640, "height": 360})
    if code != 201:
        step("1. register camera", False, f"POST /cameras -> {code}; is the stack up at {BACKEND}?")
        return
    cid = cam["id"]
    try:
        t0 = time.monotonic()
        ok = wait(lambda: status(cid).get("state") == "connected", 30)
        if not step("1. register camera and wait for Đã kết nối", bool(ok), f"{time.monotonic() - t0:.1f} s"):
            return

        before = status(cid)["reconnect_count"]
        camctl("stop")
        stopped = time.monotonic()
        lost = wait(lambda: status(cid).get("state") == "lost" and time.monotonic(), 20, interval=0.05)
        detect = lost - stopped if lost else None
        retrying = wait(lambda: status(cid).get("state") == "reconnecting", 20, interval=0.05)
        step("2. stop publisher: Mất kết nối then Đang kết nối lại", bool(lost and retrying),
             f"detected in {detect:.2f} s (limit {T_RUN + TICK} s)" if detect else "never lost")
        step("2b. detection time <= T_run + tick", detect is not None and detect <= T_RUN + TICK,
             f"{detect:.2f} s" if detect else "")

        camctl("start")
        started = time.monotonic()
        back = wait(lambda: status(cid).get("state") == "connected", 60, interval=0.2)
        step("3. start publisher: Đã kết nối again", bool(back), f"{time.monotonic() - started:.1f} s after restart")

        after = status(cid)["reconnect_count"]
        chain = [(e["from_state"], e["to_state"], e["kind"]) for e in events(cid)]
        expected = [("connected", "lost", "incident"), ("lost", "reconnecting", "recovery"),
                    ("reconnecting", "connected", "recovery")]
        has_chain = any(chain[i] == expected[0] for i in range(len(chain))) and chain[-1] == expected[2]
        step("4. reconnect count went up and /events has the chain", after > before and has_chain,
             f"reconnects {before} -> {after}; {len(chain)} events")

        n_events = len(events(cid))
        http("PATCH", f"/cameras/{cid}", {"fps": 5})
        reconnected = wait(lambda: status(cid).get("state") == "connected", 30)
        new = events(cid)[n_events:]
        step("5. PATCH camera FPS: no incident, reconnect count unchanged",
             bool(reconnected) and new[0]["kind"] == "config" and all(e["kind"] != "incident" for e in new)
             and status(cid)["reconnect_count"] == after, ", ".join(f"{e['kind']}:{e['to_state']}" for e in new))
    finally:
        camctl("start")
        pid = next((p["pid"] for p in http("GET", "/system")[1]["metrics"].get("processes", [])
                    if p["camera"] == cid), None)
        code, _ = http("DELETE", f"/cameras/{cid}")
        gone = wait(lambda: all(p["camera"] != cid for p in http("GET", "/system")[1]["metrics"]["processes"]), 5)
        alive = subprocess.run(["docker", "compose", "exec", "-T", "backend", "kill", "-0", str(pid)],
                               capture_output=True).returncode == 0 if pid else False
        step("6. delete camera: its ffmpeg is gone", code == 204 and bool(gone) and not alive, f"pid {pid}")


if __name__ == "__main__":
    main()
    print(f"\n{'PASS' if results and all(results) else 'FAIL'}: {sum(results)}/{len(results)} steps")
    sys.exit(0 if results and all(results) else 1)
