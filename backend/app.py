"""HTTP API. Keeps one Worker running per enabled camera, supervises it, and serves the cameras' latest frames."""
import asyncio
import dataclasses
import logging
import os
import time
from datetime import datetime, timezone
from typing import Annotated
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Response, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from backend import delivery
from backend.command import build_command, select_profile
from backend.events import AlertGate, EventStore
from backend.hub import Frame, FrameHub
from backend.metrics import LatencyStats, RateMeter, SystemSampler
from backend.probe import probe
from backend.registry import Registry
from backend.schemas import CameraIn, CameraPatch, mask_text, public
from backend.supervisor import Supervisor, Timing
from backend.worker import Worker


# Changing any of these changes the ffmpeg command, so the worker must restart.
RESTART_FIELDS = {"url", "fps", "width", "height"}


TICK = 0.5  # how often the supervisors check their timers


def create_app(db_path, command=None, delivery_fps=10, worker_class=Worker, timing=Timing(),
               decode="cpu") -> FastAPI:
    capabilities = probe()
    profile, fallback_reason = select_profile(decode)
    if fallback_reason:
        logging.getLogger("uvicorn.error").warning(fallback_reason)
    command = command or (lambda camera: build_command(camera, profile))
    registry, hub, workers = Registry(db_path), FrameHub(), {}
    receive_fps: dict[int, RateMeter] = {}
    latency: dict[int, LatencyStats] = {}
    sampler, metrics = SystemSampler(), {}
    events, alerts = EventStore(db_path), AlertGate()
    supervisors: dict[int, Supervisor] = {}
    exited: set[int] = set()            # cameras whose current worker exited since the last tick
    last_error: dict[int, str] = {}
    lock = asyncio.Lock()               # supervisor events and their actions run one at a time

    async def start_worker(camera):
        def on_frame(jpeg, frame_id, t_recv):
            if workers.get(camera.id) is not worker:   # a worker being stopped: its last frames are not news
                return
            hub.put(camera.id, Frame(jpeg, frame_id, t_recv, camera_fps=camera.fps))
            receive_fps[camera.id].tick(time.monotonic())
            transition(camera, "frame")   # never returns actions; records "first frame" if it connects

        def on_exit(code, tail):
            if workers.get(camera.id) is worker:   # a worker we stopped on purpose is not news
                exited.add(camera.id)
                last_error[camera.id] = mask_text("\n".join(tail[-3:]) or f"ffmpeg exited with code {code}")

        worker = workers[camera.id] = worker_class(command(camera), on_frame, on_exit)
        await worker.start()

    async def stop_worker(camera_id):
        worker = workers.pop(camera_id, None)
        if worker:
            await worker.stop()
        hub.drop(camera_id)  # no stale image once the camera is gone

    def transition(camera, event):
        """Feed one event to the camera's supervisor; store an event if its state changed. Returns the actions."""
        sup = supervisors[camera.id]
        before = sup.state
        now = time.monotonic()
        actions = sup.handle(event, now, fps=camera.fps)
        if sup.state != before or event == "config" and actions:
            kind = ("config" if event == "config" else "toggle" if event in ("enable", "disable")
                    else "incident" if "incident" in actions else "recovery")
            alert = alerts.decide(camera.id, now) if kind == "incident" else None
            events.add(camera.id, camera.name, before, sup.state, kind, sup.reason, alert)
        return actions

    async def apply(camera, event):
        """Feed one event to the camera's supervisor and carry out its actions."""
        async with lock:
            if camera.id not in supervisors:
                return []
            actions = transition(camera, event)
            for action in actions:
                if action == "kill":
                    await stop_worker(camera.id)
                elif action == "start":
                    await start_worker(registry.get(camera.id) or camera)
                elif action == "reconnect":
                    registry.count_reconnect(camera.id)
                # "incident": alerts come with #08
            return actions

    async def supervise():
        while True:
            for camera_id in list(supervisors):
                camera = registry.get(camera_id)
                if camera is None:
                    continue
                if camera_id in exited:
                    exited.discard(camera_id)
                    await apply(camera, "exit")
                await apply(camera, "tick")
            await asyncio.sleep(TICK)

    async def sample_metrics():
        while True:
            now = time.monotonic()
            snap = sampler.sample({cid: w.pid for cid, w in workers.items() if getattr(w, "pid", None)})
            metrics.update(
                system={"cpu_percent": snap["cpu_percent"], "memory_used": snap["memory_used"],
                        "memory_total": snap["memory_total"],
                        "gpu": {"percent": None, "reason": capabilities["gpu"]["reason"]}},
                processes=snap["processes"],
                cameras={cid: {"fps_in": round(receive_fps[cid].rate(now), 1), "latency": latency[cid].summary()}
                         for cid in list(supervisors)})
            await asyncio.sleep(1)

    async def add_camera(camera):
        supervisors[camera.id] = Supervisor(camera.fps, timing, now=time.monotonic())
        receive_fps[camera.id] = RateMeter(start=time.monotonic())
        latency[camera.id] = LatencyStats()
        if camera.enabled:
            await start_worker(camera)
        else:
            supervisors[camera.id].handle("disable", time.monotonic())

    async def reconcile(old, new) -> bool:
        """Make the worker match the camera's new desired state. Returns True if it was restarted."""
        if old.enabled and new.enabled and any(getattr(old, f) != getattr(new, f) for f in RESTART_FIELDS):
            event = "config"
        elif old.enabled != new.enabled:
            event = "enable" if new.enabled else "disable"
        else:
            return False
        await apply(new, event)
        return event == "config"

    def get_or_404(camera_id):
        camera = registry.get(camera_id)
        if camera is None:
            raise HTTPException(404, f"camera {camera_id} not found")
        return camera

    @asynccontextmanager
    async def lifespan(app):
        for camera in registry.list():
            await add_camera(camera)
        tasks = [asyncio.create_task(supervise()), asyncio.create_task(sample_metrics())]
        yield
        for task in tasks:
            task.cancel()
        for camera_id in list(workers):
            await stop_worker(camera_id)
        registry.close()
        events.close()

    app = FastAPI(title="Camera streaming", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # FastAPI echoes the rejected value ("input"), which may be a URL with a password: leave it out.
        errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return JSONResponse({"detail": errors}, status_code=422)

    @app.post("/cameras", status_code=201)
    async def create_camera(body: CameraIn):
        camera = registry.create(**body.model_dump())
        await add_camera(camera)
        return public(camera)

    @app.patch("/cameras/{camera_id}")
    async def update_camera(camera_id: int, body: CameraPatch):
        old = get_or_404(camera_id)
        camera = registry.update(camera_id, **body.model_dump(exclude_unset=True))
        return {**public(camera), "worker_restarted": await reconcile(old, camera)}

    @app.get("/cameras/{camera_id}")
    async def get_camera(camera_id: int):
        return public(get_or_404(camera_id))

    @app.delete("/cameras/{camera_id}", status_code=204)
    async def delete_camera(camera_id: int):
        get_or_404(camera_id)
        async with lock:
            supervisors.pop(camera_id, None)
            receive_fps.pop(camera_id, None), latency.pop(camera_id, None)
            await stop_worker(camera_id)
        registry.delete(camera_id)

    @app.get("/cameras/{camera_id}/status")
    async def camera_status(camera_id: int):
        get_or_404(camera_id)
        return status(camera_id)

    def status(camera_id):
        sup, now = supervisors[camera_id], time.monotonic()
        since = datetime.fromtimestamp(time.time() - (now - sup.since), timezone.utc)
        return {"state": sup.state, "since": since.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "uptime": round(sup.uptime(now), 1), "reconnect_count": registry.reconnect_count(camera_id),
                "last_error": last_error.get(camera_id)}

    @app.get("/events")
    async def list_events(camera_id: int | None = None, since: datetime | None = None, until: datetime | None = None,
                          limit: Annotated[int, Query(ge=1, le=500)] = 50, offset: Annotated[int, Query(ge=0)] = 0):
        """Camera state changes, newest first. Times are ISO 8601; without a zone they are taken as UTC."""
        as_utc = lambda t: events.utc(t if t.tzinfo else t.replace(tzinfo=timezone.utc)) if t else None
        return events.query(camera_id, as_utc(since), as_utc(until), limit, offset)

    @app.get("/system")
    async def system():
        return {"capabilities": capabilities, "timing": dataclasses.asdict(timing),
                "decode": {"requested": decode, "active": profile.name, "reason": fallback_reason},
                "metrics": metrics}

    @app.get("/cameras")
    async def list_cameras():
        return [public(camera) for camera in registry.list()]

    @app.get("/", include_in_schema=False)
    async def grid_page():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/cameras/{camera_id}/snapshot.jpg")
    async def snapshot(camera_id: int):
        frame = hub.latest(camera_id)
        if frame is None:
            raise HTTPException(404, "no frame yet")
        return Response(frame.jpeg, media_type="image/jpeg")

    @app.websocket("/ws")
    async def ws(websocket: WebSocket):
        def on_latency(camera_id, ms):
            if camera_id in latency and 0 <= ms < 60_000:   # ignore nonsense from a browser with a wrong clock
                latency[camera_id].add(ms)

        await delivery.serve(websocket, hub, delivery_fps,
                             status=lambda camera_id: status(camera_id) if camera_id in supervisors else None,
                             metrics=lambda: metrics, on_latency=on_latency, events=events)

    return app


def main() -> FastAPI:
    """Entry point: uvicorn --factory backend.app:main"""
    env = {f.name: float(os.environ[f.name.upper()]) for f in dataclasses.fields(Timing) if f.name.upper() in os.environ}
    return create_app(os.environ.get("CAMERA_DB", "cameras.db"), decode=os.environ.get("DECODE", "cpu"),
                      timing=Timing(**env))
