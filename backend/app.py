"""HTTP API. Keeps one Worker running per enabled camera and serves the cameras' latest frames."""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from backend import delivery
from backend.command import build_command
from backend.hub import Frame, FrameHub
from backend.registry import Registry
from backend.schemas import CameraIn, CameraPatch, public
from backend.worker import Worker


# Changing any of these changes the ffmpeg command, so the worker must restart.
RESTART_FIELDS = {"url", "fps", "width", "height"}


def create_app(db_path, command=build_command, delivery_fps=10, worker_class=Worker) -> FastAPI:
    registry, hub, workers = Registry(db_path), FrameHub(), {}

    async def start_worker(camera):
        def on_frame(jpeg, frame_id, t_recv):
            hub.put(camera.id, Frame(jpeg, frame_id, t_recv, camera_fps=camera.fps))

        workers[camera.id] = worker_class(command(camera), on_frame)
        await workers[camera.id].start()

    async def stop_worker(camera_id):
        worker = workers.pop(camera_id, None)
        if worker:
            await worker.stop()
        hub.drop(camera_id)  # no stale image once the camera is gone

    async def reconcile(old, new) -> bool:
        """Make the worker match the camera's new desired state. Returns True if it was restarted."""
        if old.enabled and new.enabled and any(getattr(old, f) != getattr(new, f) for f in RESTART_FIELDS):
            await workers.pop(new.id).stop()
            await start_worker(new)
            return True
        if old.enabled and not new.enabled:
            await stop_worker(new.id)
        elif new.enabled and not old.enabled:
            await start_worker(new)
        return False

    def get_or_404(camera_id):
        camera = registry.get(camera_id)
        if camera is None:
            raise HTTPException(404, f"camera {camera_id} not found")
        return camera

    @asynccontextmanager
    async def lifespan(app):
        for camera in registry.list():
            if camera.enabled:
                await start_worker(camera)
        yield
        for worker in workers.values():
            await worker.stop()
        registry.close()

    app = FastAPI(title="Camera streaming", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # FastAPI echoes the rejected value ("input"), which may be a URL with a password: leave it out.
        errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return JSONResponse({"detail": errors}, status_code=422)

    @app.post("/cameras", status_code=201)
    async def create_camera(body: CameraIn):
        camera = registry.create(**body.model_dump())
        if camera.enabled:
            await start_worker(camera)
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
        await stop_worker(camera_id)
        registry.delete(camera_id)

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
        await delivery.serve(websocket, hub, delivery_fps)

    return app


def main() -> FastAPI:
    """Entry point: uvicorn --factory backend.app:main"""
    return create_app(os.environ.get("CAMERA_DB", "cameras.db"))
