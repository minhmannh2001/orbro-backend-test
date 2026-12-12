"""What the camera API accepts and returns: validation rules and password masking."""
import dataclasses
import re
from typing import Annotated
from urllib.parse import urlsplit, urlunsplit

from pydantic import AfterValidator, BaseModel, Field, field_validator


def mask_url(url: str) -> str:
    """rtsp://user:secret@host/path -> rtsp://user:***@host/path. The real URL stays in the DB for ffmpeg."""
    parts = urlsplit(url)
    if parts.password is None:
        return url
    host = parts.netloc.rpartition("@")[2]
    return urlunsplit(parts._replace(netloc=f"{parts.username}:***@{host}"))


def mask_text(text: str) -> str:
    """Masks every user:password@ in free text, e.g. an ffmpeg error line that quotes the camera URL."""
    return re.sub(r"(://[^:/@\s]*:)[^@\s]*@", r"\1***@", text)


def public(camera) -> dict:
    """A camera as the API shows it."""
    return {**dataclasses.asdict(camera), "url": mask_url(camera.url)}


def _rtsp_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "rtsp":
        raise ValueError("must start with rtsp:// (only RTSP cameras are supported)")
    if not parts.hostname:
        raise ValueError("must include a host, e.g. rtsp://192.168.1.10:554/stream1")
    return url


def _even(value: int) -> int:
    if value % 2:
        raise ValueError("must be even (the JPEG encoder needs even dimensions)")
    return value


Name = Annotated[str, Field(min_length=1, max_length=100)]
Url = Annotated[str, AfterValidator(_rtsp_url)]
Fps = Annotated[int, Field(ge=1, le=60)]
Width = Annotated[int, Field(ge=32, le=3840), AfterValidator(_even)]
Height = Annotated[int, Field(ge=32, le=2160), AfterValidator(_even)]


class CameraIn(BaseModel):
    name: Name
    url: Url
    fps: Fps
    width: Width
    height: Height
    enabled: bool = True


class CameraPatch(BaseModel):
    """Only the fields sent are changed. Same rules as CameraIn; null is not allowed."""
    name: Name | None = None
    url: Url | None = None
    fps: Fps | None = None
    width: Width | None = None
    height: Height | None = None
    enabled: bool | None = None

    @field_validator("*")
    @classmethod
    def _not_null(cls, value):
        if value is None:
            raise ValueError("cannot be null; leave the field out to keep it")
        return value
