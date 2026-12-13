#!/usr/bin/env python3
"""Benchmark: 4 -> 8 -> 16 -> 32 -> 48 -> 64 cameras, 2 minutes each, 13 looping 1080p files (issue 13).

    python3 scripts/bench.py                     # all levels, ~15 minutes
    python3 scripts/bench.py --levels 4,8 --seconds 30

Runs its own compose project (orbro-bench, ports 28000/28554, its own volume, removed at the end), so the
dev stack and its cameras are not touched. Needs only Docker and Python's standard library on the host.
Per level it measures:
  - receive FPS per camera, CPU% and RSS per ffmpeg and of the backend      (GET /system, every ~2 s)
  - CPU and memory per container: backend, simulator (mediamtx+publisher),
    and the fake viewer                                                       (docker stats)
  - delivered FPS and System latency p50/p95 seen by a fake viewer watching
    every camera over one WebSocket                                           (scripts/bench_viewer.py)
It stops early at the breakpoint: mean FPS below 80% of the camera FPS.
Writes bench/<timestamp>/{levels.csv, cameras.csv, summary.md, system.json}.
"""
import argparse
import csv
import datetime
import json
import os
import platform
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT, PORT, RTSP_PORT = "orbro-bench", 28000, 28554
BACKEND = f"http://localhost:{PORT}"
VIDEOS = ["chair.mp4", "door.mp4", "fall2.mp4", "far.mp4", "garden.mp4", "garden2.mp4", "hide.mp4", "jump.mp4",
          "kickboard.mp4", "kitchen.mp4", "lpr.mp4", "slip.mp4", "sofa.mp4"]   # the 13 files that are 1080p
CAMERA = {"fps": 15, "width": 640, "height": 360}
VIEWER = f"{PROJECT}-viewer"


# ---- pure parts (tested in tests/scripts/test_bench.py) ----

def _mean(values):
    return round(statistics.fmean(values), 2) if values else None


def summarize(cameras, system_samples, viewer, docker_samples) -> dict:
    """One row for a level from: GET /system "metrics" snapshots, the viewer's result, docker stats samples
    ({"backend"|"mediamtx"|"publisher"|"viewer": (cpu %, memory bytes)})."""
    per_camera = [statistics.fmean(s["cameras"][c]["fps_in"] for s in system_samples)
                  for c in system_samples[0]["cameras"]]
    ffmpeg = [p for s in system_samples for p in s["processes"] if p["role"] == "ffmpeg"]
    docker = lambda name, i: [d[name][i] for d in docker_samples if name in d]
    return {
        "cameras": cameras,
        "fps_in_mean": _mean(per_camera), "fps_in_min": round(min(per_camera), 2),
        "fps_out_mean": _mean([c["fps"] for c in viewer["cameras"].values()]),
        "latency_p50_ms": viewer["latency_ms"]["p50"], "latency_p95_ms": viewer["latency_ms"]["p95"],
        "dropped": viewer["dropped"],
        "cpu_backend_pct": _mean(docker("backend", 0)),
        "cpu_ffmpeg_pct_per_camera": _mean([p["cpu_percent"] for p in ffmpeg]),
        "cpu_source_pct": _mean([a + b for a, b in zip(docker("mediamtx", 0), docker("publisher", 0))]),
        "cpu_viewer_pct": _mean(docker("viewer", 0)),
        "vm_cpu_pct": _mean([s["system"]["cpu_percent"] for s in system_samples]),
        "ram_backend_mb": _mean([m / 1e6 for m in docker("backend", 1)]),
        "rss_ffmpeg_mb_per_camera": _mean([p["rss"] / 1e6 for p in ffmpeg]),
        "vm_ram_used_gb": _mean([s["system"]["memory_used"] / 1e9 for s in system_samples]),
    }


def broke(row, camera_fps, cell_fps) -> bool:
    """The system no longer keeps up: cameras get less than 80% of the camera FPS,
    or the viewer gets less than 80% of the cell FPS it asked for."""
    return row["fps_in_mean"] < 0.8 * camera_fps or row["fps_out_mean"] < 0.8 * cell_fps


def markdown(rows, breakpoint, camera_fps, cell_fps) -> str:
    head = ("| Camera | FPS nhận TB / min | FPS tới người xem | Trễ p50 / p95 (ms) | CPU backend (container) "
            "| CPU / ffmpeg | CPU nguồn giả lập | RAM backend | RSS / ffmpeg | Ghi chú |")
    lines = [head, "|" + "---|" * 10]
    for r in rows:
        note = (f"**điểm gãy** (< 80% của {camera_fps} fps camera / {cell_fps} fps ô)"
                if r["cameras"] == breakpoint else "")
        lines.append(f"| {r['cameras']} | {r['fps_in_mean']} / {r['fps_in_min']} | {r['fps_out_mean']} "
                     f"| {r['latency_p50_ms']} / {r['latency_p95_ms']} | {r['cpu_backend_pct']}% "
                     f"| {r['cpu_ffmpeg_pct_per_camera']}% | {r['cpu_source_pct']}% | {r['ram_backend_mb']:.0f} MB "
                     f"| {r['rss_ffmpeg_mb_per_camera']:.0f} MB | {note} |")
    return "\n".join(lines) + "\n"


# ---- running the stack ----

def compose_env(cameras):
    return {**os.environ, "COMPOSE_PROJECT_NAME": PROJECT, "BACKEND_PORT": str(PORT), "RTSP_PORT": str(RTSP_PORT),
            "CAMERA_COUNT": str(cameras), "VIDEO_FILES": ",".join(VIDEOS)}


def compose(cameras, *args, **kw):
    return subprocess.run(["docker", "compose", *args], cwd=ROOT, env=compose_env(cameras), check=True,
                          capture_output=True, text=True, **kw)


def http(method, path, body=None):
    req = urllib.request.Request(BACKEND + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read() or "null")


def wait(predicate, timeout, interval=0.5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if predicate():
                return True
        except (urllib.error.URLError, ConnectionError, KeyError):
            pass
        time.sleep(interval)
    return False


def docker_stats():
    """{"backend"|"mediamtx"|"publisher"|"viewer": (cpu %, memory bytes)} for this project's containers."""
    out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{json .}}"],
                         capture_output=True, text=True).stdout
    units = {"B": 1, "KiB": 1024, "MiB": 1024 ** 2, "GiB": 1024 ** 3}
    result = {}
    for line in out.splitlines():
        s = json.loads(line)
        if not s["Name"].startswith(PROJECT):
            continue
        name = "viewer" if s["Name"] == VIEWER else s["Name"][len(PROJECT) + 1:].rsplit("-", 1)[0]
        used = s["MemUsage"].split("/")[0].strip()
        number = used.rstrip("BKMGi")
        result[name] = (float(s["CPUPerc"].rstrip("%")), float(number) * units[used[len(number):]])
    return result


def run_level(cameras, seconds, out, cell_fps):
    print(f"[{cameras} cameras] starting simulator and registering", flush=True)
    compose(cameras, "up", "-d", "publisher")       # recreated with the new CAMERA_COUNT
    for cam in http("GET", "/cameras"):
        http("DELETE", f"/cameras/{cam['id']}")
    ids = [http("POST", "/cameras", {"name": f"cam{i:02d}", "url": f"rtsp://mediamtx:8554/cam{i:02d}", **CAMERA})["id"]
           for i in range(1, cameras + 1)]
    connected = wait(lambda: all(http("GET", f"/cameras/{i}/status")["state"] == "connected" for i in ids), 90)
    if not connected:
        print(f"[{cameras} cameras] not all connected after 90 s; measuring anyway", flush=True)
    time.sleep(10)   # warm-up: receive FPS is averaged over 5 s

    script = (ROOT / "scripts" / "bench_viewer.py").read_text()
    viewer = subprocess.Popen(
        ["docker", "compose", "run", "--rm", "--no-deps", "-T", "--name", VIEWER, "backend", "python", "-",
         "ws://backend:8000/ws", ",".join(map(str, ids)), str(seconds), str(cell_fps)],
        cwd=ROOT, env=compose_env(cameras), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    viewer.stdin.write(script)
    viewer.stdin.close()
    system, docker = [], []
    while viewer.poll() is None:
        system.append(http("GET", "/system")["metrics"])
        docker.append(docker_stats())          # takes ~2 s
    result = json.loads(viewer.stdout.read().strip().splitlines()[-1])

    row = summarize(cameras, system, result, docker)
    with open(out / "cameras.csv", "a", newline="") as f:
        w = csv.writer(f)
        for cid in system[0]["cameras"]:
            ff = [p for s in system for p in s["processes"] if p["camera"] == int(cid)]
            w.writerow([cameras, cid, round(statistics.fmean(s["cameras"][cid]["fps_in"] for s in system), 2),
                        result["cameras"].get(cid, {}).get("fps"), _mean([p["cpu_percent"] for p in ff]),
                        _mean([p["rss"] / 1e6 for p in ff])])
    print(f"[{cameras} cameras] {row}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--levels", default="4,8,16,32,48,64")
    ap.add_argument("--seconds", type=float, default=120)
    ap.add_argument("--cell-fps", type=float, default=CAMERA["fps"], help="FPS the fake viewer asks for per cell")
    ap.add_argument("--keep", action="store_true", help="leave the bench stack running")
    args = ap.parse_args()
    levels = [int(n) for n in args.levels.split(",")]

    out = ROOT / "bench" / datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    (out / "cameras.csv").write_text("cameras,camera_id,fps_in,fps_out,ffmpeg_cpu_pct,ffmpeg_rss_mb\n")
    print(f"results in {out}", flush=True)

    compose(levels[0], "up", "-d", "--build", timeout=900)
    rows, breakpoint = [], None
    try:
        if not wait(lambda: http("GET", "/system")["metrics"], 60):
            raise SystemExit("bench backend did not come up")
        info = subprocess.run(["docker", "info", "--format", "{{json .}}"], capture_output=True, text=True).stdout
        docker_info = json.loads(info) if info else {}
        (out / "system.json").write_text(json.dumps({
            "host": {"os": platform.platform(), "machine": platform.machine(), "cpus": os.cpu_count()},
            "docker_vm": {"cpus": docker_info.get("NCPU"), "memory_bytes": docker_info.get("MemTotal")},
            "camera": CAMERA, "cell_fps": args.cell_fps, "videos": VIDEOS, "seconds_per_level": args.seconds,
            "backend_system": http("GET", "/system"),
        }, indent=2))
        for cameras in levels:
            rows.append(run_level(cameras, args.seconds, out, args.cell_fps))
            if broke(rows[-1], CAMERA["fps"], args.cell_fps):
                breakpoint = cameras
                print(f"breakpoint at {cameras} cameras; stopping", flush=True)
                break
    finally:
        if rows:
            with open(out / "levels.csv", "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
            summary = f"FPS camera {CAMERA['fps']}, {CAMERA['width']}x{CAMERA['height']}; FPS ô {args.cell_fps:g}.\n\n"
            summary += markdown(rows, breakpoint, CAMERA["fps"], args.cell_fps)
            if breakpoint is None:
                summary += f"\nKhông có điểm gãy: {rows[-1]['cameras']} camera vẫn đạt ≥ 80% FPS camera và FPS ô.\n"
            (out / "summary.md").write_text(summary)
            print("\n" + summary)
        if not args.keep:
            compose(levels[0], "down", "--volumes", timeout=300)


if __name__ == "__main__":
    main()
