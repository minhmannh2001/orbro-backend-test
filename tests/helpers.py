"""Helpers shared by the test suites."""
import struct


def jpeg_size(data):
    """(width, height) from the JPEG's SOF marker."""
    assert data[:2] == b"\xff\xd8", "not a JPEG"
    i = 2
    while i < len(data):
        marker, length = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
        if 0xC0 <= marker <= 0xC2:
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        i += 2 + length
    raise AssertionError("no SOF marker")


def pattern_command(camera):
    """Same output side as the real command, but the input is ffmpeg's synthetic 30 fps test pattern."""
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-re", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30",
            "-vf", f"fps={camera.fps},scale={camera.width}:{camera.height}", "-c:v", "mjpeg", "-q:v", "5",
            "-f", "image2pipe", "-"]
