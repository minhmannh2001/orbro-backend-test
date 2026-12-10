"""HTTP API. Starts one Worker per registered camera and serves each camera's latest frame."""
import dataclasses
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel

from backend.command import build_command
from backend.hub import Frame, FrameHub
from backend.registry import Registry
from backend.worker import Worker


class CameraIn(BaseModel):
    name: str
    url: str
    fps: int
    width: int
    height: int


def create_app(db_path, command=build_command) -> FastAPI:
    registry, hub, workers = Registry(db_path), FrameHub(), {}

    async def start_worker(camera):
        def on_frame(jpeg, frame_id, t_recv):
            hub.put(camera.id, Frame(jpeg, frame_id, t_recv))

        workers[camera.id] = Worker(command(camera), on_frame)
        await workers[camera.id].start()

    @asynccontextmanager
    async def lifespan(app):
        for camera in registry.list():
            await start_worker(camera)
        yield
        for worker in workers.values():
            await worker.stop()
        registry.close()

    app = FastAPI(title="Camera streaming", lifespan=lifespan)

    @app.post("/cameras", status_code=201)
    async def create_camera(body: CameraIn):
        camera = registry.create(**body.model_dump())
        await start_worker(camera)
        return dataclasses.asdict(camera)

    @app.get("/cameras/{camera_id}/snapshot.jpg")
    async def snapshot(camera_id: int):
        frame = hub.latest(camera_id)
        if frame is None:
            raise HTTPException(404, "no frame yet")
        return Response(frame.jpeg, media_type="image/jpeg")

    return app


def main() -> FastAPI:
    """Entry point: uvicorn --factory backend.app:main"""
    return create_app(os.environ.get("CAMERA_DB", "cameras.db"))
