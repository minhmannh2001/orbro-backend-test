"""Behaviour of the source simulator (issue 01): each camera path serves its video file over RTSP."""
import json
import subprocess

import pytest

from conftest import CAMERA_COUNT, ENV, ROOT, VIDEO_DIR, compose, in_publisher, probe, wait_for


def source_resolution(filename):
    r = in_publisher("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                     "-of", "json", f"/videos/{filename}", check=True)
    s = json.loads(r.stdout)["streams"][0]
    return s["width"], s["height"]


def test_each_camera_path_serves_its_video_as_h264(simulator):
    # Documented mapping: camera i uses file (i-1) mod n of the videos sorted by name.
    files = sorted(p.name for p in VIDEO_DIR.glob("*.mp4"))
    for i in range(1, CAMERA_COUNT + 1):
        path = f"cam{i:02d}"
        assert wait_for(lambda: probe(path) is not None, timeout=30), f"{path} never became readable"
        stream = probe(path)
        assert stream["codec_name"] == "h264"
        assert (stream["width"], stream["height"]) == source_resolution(files[(i - 1) % len(files)])

    assert probe(f"cam{CAMERA_COUNT + 1:02d}") is None, "paths beyond CAMERA_COUNT must not exist"


def run_publisher(tmp_path, **env):
    """Run the publisher once against an arbitrary video directory (mounted at /empty)."""
    args = ["run", "--rm", "--no-deps", "-e", "VIDEO_DIR=/empty", "-v", f"{tmp_path}:/empty"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    return compose(*args, "publisher", check=False, timeout=120)


def test_empty_video_dir_fails_with_actionable_message(simulator, tmp_path):
    r = run_publisher(tmp_path)
    assert r.returncode != 0
    assert "no .mp4 files" in r.stderr and "data/b1_streaming" in r.stderr


def test_video_files_selects_which_file_each_camera_loops(simulator):
    # RTSP_BASE points nowhere so this run cannot disturb the real publishers; we only read its mapping.
    r = compose("run", "--rm", "--no-deps", "-e", "CAMERA_COUNT=3", "-e", "VIDEO_FILES=lpr.mp4,helmet.mp4",
                "-e", "RTSP_BASE=rtsp://127.0.0.1:1", "publisher", "timeout", "3", "bash", "/app/simulator/publish.sh",
                check=False, timeout=120)
    assert "cam01 <- lpr.mp4" in r.stdout
    assert "cam02 <- helmet.mp4" in r.stdout
    assert "cam03 <- lpr.mp4" in r.stdout


def test_missing_listed_video_fails_naming_the_file(simulator):
    r = compose("run", "--rm", "--no-deps", "-e", "VIDEO_FILES=lpr.mp4,nope.mp4", "publisher",
                check=False, timeout=120)
    assert r.returncode != 0
    assert "nope.mp4" in r.stderr


@pytest.mark.slow
def test_loop_seam_does_not_interrupt_the_jpeg_stream(simulator):
    """chair.mp4 (cam01) is 4.6 s long, so 50 s of reading crosses the loop seam ~10 times."""
    seconds, fps = 50, 15
    script = (ROOT / "tests" / "simulator" / "read_jpeg_stream.py").read_text()
    r = subprocess.run(["docker", "compose", "exec", "-T", "publisher", "python", "-", "rtsp://mediamtx:8554/cam01",
                        str(seconds), str(fps)], cwd=ROOT, env=ENV, input=script, capture_output=True, text=True,
                       timeout=seconds + 60)
    stats = json.loads(r.stdout)
    print(stats)  # kept in the test log as evidence for the report
    streamed = seconds - stats["first"]
    assert stats["frames"] >= 0.9 * fps * streamed, stats
    assert stats["max_gap"] < 3.0, stats  # T_run: a seam must never look like an incident


def test_camctl_stop_takes_a_camera_offline_and_start_brings_it_back(simulator):
    try:
        assert in_publisher("camctl", "stop", "cam02").returncode == 0
        assert wait_for(lambda: probe("cam02") is None, timeout=10), "cam02 still served after stop"
        assert probe("cam01") is not None, "stopping one camera must not affect the others"
    finally:
        assert in_publisher("camctl", "start", "cam02").returncode == 0
    assert wait_for(lambda: probe("cam02") is not None, timeout=15), "cam02 did not come back after start"
