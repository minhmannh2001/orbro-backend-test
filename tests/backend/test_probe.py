"""Platform Probe (issue 09): what the machine and ffmpeg can do, from sample tool output.
Never crashes when a tool is missing."""
from backend.probe import probe

HWACCELS = "Hardware acceleration methods:\nvdpau\ncuda\nvaapi\ndrm\nopencl\nvulkan\n\n"
ENCODERS = """Encoders:
 V..... = Video
 ------
 V....D a64multi             Multicolor charset for Commodore 64 (codec a64_multi)
 VFS... mjpeg                MJPEG (Motion JPEG)
 V....D mjpeg_vaapi          MJPEG (VAAPI) (codec mjpeg)
"""
FILTERS = """Filters:
  T.. = Timeline support
 ... abench            A->A       Benchmark part of a filtergraph.
 T.C drawtext          V->V       Draw text on top of video frames using libfreetype library.
 ... fps               V->V       Force constant framerate.
 ..C scale             V->V       Scale the input video size and/or convert the image format.
"""
VERSION = "ffmpeg version 5.1.9-0+deb12u1 Copyright (c) 2000-2026 the FFmpeg developers\nbuilt with gcc 12\n"


def fake_run(outputs):
    """A command runner that answers from `outputs` (keyed by the args after the program name);
    a program not listed is missing."""
    def run(args):
        if args[0] not in outputs:
            raise FileNotFoundError(args[0])
        return outputs[args[0]][" ".join(args[1:])]
    return run


FFMPEG = {"ffmpeg": {"-hide_banner -hwaccels": HWACCELS, "-hide_banner -encoders": ENCODERS,
                     "-hide_banner -filters": FILTERS, "-version": VERSION}}


def test_reads_ffmpeg_capabilities_from_its_output():
    caps = probe(run=fake_run(FFMPEG), exists=lambda path: False)
    assert caps["ffmpeg"] == {"version": "5.1.9-0+deb12u1", "hwaccels": ["vdpau", "cuda", "vaapi", "drm", "opencl", "vulkan"],
                              "mjpeg_encoder": True, "filters": {"scale": True, "fps": True, "drawtext": True}}


def test_missing_ffmpeg_and_gpu_tools_still_give_valid_capabilities():
    caps = probe(run=fake_run({}), exists=lambda path: False)
    assert caps["ffmpeg"] is None
    assert caps["gpu"] == {"devices": [], "meter": "none",
                           "reason": "no GPU visible to this process (no /dev/dri, no nvidia-smi)"}
    assert caps["cpu_count"] >= 1 and caps["memory_bytes"] > 0 and caps["arch"]


def test_detects_container_and_gpu_devices():
    caps = probe(run=fake_run({**FFMPEG, "nvidia-smi": {"-L": "GPU 0: NVIDIA L4 (UUID: GPU-1)\n"}}),
                 exists=lambda path: path in ("/.dockerenv", "/dev/dri"))
    assert caps["in_container"] is True
    assert caps["gpu"]["devices"] == ["/dev/dri", "GPU 0: NVIDIA L4 (UUID: GPU-1)"]
    assert caps["gpu"]["meter"] == "none" and "no GPU meter implemented yet" in caps["gpu"]["reason"]
