"""Decode Profile + FFmpeg Command Builder (pure)."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Profile:
    """How one decode method changes the ffmpeg command. Hardware profiles are added here later."""
    name: str
    input_args: list[str] = field(default_factory=list)   # e.g. -hwaccel ...
    pre_filters: list[str] = field(default_factory=list)  # e.g. hwdownload, run before fps/scale


CPU = Profile("cpu")


def build_command(camera, profile: Profile = CPU) -> list[str]:
    """Read the camera's RTSP stream, resample to the camera FPS and resolution, write JPEGs to stdout.

    The image is converted to full-range yuv420p and tagged as such: JPEG is full range by definition,
    and this avoids swscaler's "deprecated pixel format" warning that yuvj420p triggers.
    """
    filters = [*profile.pre_filters, f"fps={camera.fps}",
               f"scale={camera.width}:{camera.height}:out_range=full", "format=yuv420p"]
    return ["ffmpeg", "-hide_banner", "-loglevel", "warning",
            "-rtsp_transport", "tcp", "-fflags", "nobuffer", *profile.input_args, "-i", camera.url,
            "-an", "-vf", ",".join(filters),
            "-c:v", "mjpeg", "-q:v", "5", "-color_range", "pc", "-strict", "-1",
            "-f", "image2pipe", "-"]
