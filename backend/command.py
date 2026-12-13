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
               f"scale={camera.width}:{camera.height}:out_range=full:flags=bilinear", "format=yuv420p"]
    # One thread per ffmpeg: with one process per camera the cores are already shared out, and ffmpeg's own
    # threading costs ~45% more CPU in total (measured: 0.32 vs 0.46 core for 1080p30 -> 640x360@15).
    # Bilinear instead of the default bicubic saves another ~20% (0.245 core) at this 3x downscale.
    return ["ffmpeg", "-hide_banner", "-loglevel", "warning",
            "-rtsp_transport", "tcp", "-fflags", "nobuffer", "-threads", "1", *profile.input_args, "-i", camera.url,
            "-an", "-vf", ",".join(filters), "-threads", "1",
            "-c:v", "mjpeg", "-q:v", "5", "-color_range", "pc", "-strict", "-1",
            "-f", "image2pipe", "-"]


PROFILES = {CPU.name: CPU}  # a hardware profile joins here, with a check against the Probe's Capabilities


def select_profile(requested: str) -> tuple[Profile, str | None]:
    """DECODE setting -> the profile to use, and why it is not the one asked for (None if it is)."""
    if requested in PROFILES:
        return PROFILES[requested], None
    if requested == "auto":
        return CPU, "DECODE=auto is reserved for choosing the best profile by trial; for now it uses cpu"
    return CPU, f"decode profile '{requested}' is not available here; using cpu"
