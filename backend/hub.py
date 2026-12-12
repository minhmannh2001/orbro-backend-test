"""Frame Hub: the latest JPEG of each camera. Overwrite only; no queue, never blocks."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Frame:
    jpeg: bytes
    frame_id: int
    t_recv: float
    camera_fps: int | None = None      # what the worker was asked for
    source_fps: float | None = None    # what the camera really sends, once known (#10)


class FrameHub:
    def __init__(self):
        self._latest: dict[int, Frame] = {}

    def put(self, camera_id: int, frame: Frame) -> None:
        self._latest[camera_id] = frame

    def latest(self, camera_id: int) -> Frame | None:
        return self._latest.get(camera_id)

    def drop(self, camera_id: int) -> None:
        self._latest.pop(camera_id, None)
