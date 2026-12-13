"""Benchmark harness (issue 13): turning raw samples into one row per level, the breakpoint rule, the table."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from bench import broke, markdown, summarize  # noqa: E402


def system_sample(fps_in, ffmpeg_cpu=20.0, rss=180e6):
    return {"cameras": {str(i + 1): {"fps_in": f} for i, f in enumerate(fps_in)},
            "processes": [{"role": "backend", "camera": None, "cpu_percent": 5.0, "rss": 60e6}]
                         + [{"role": "ffmpeg", "camera": i + 1, "cpu_percent": ffmpeg_cpu, "rss": rss}
                            for i in range(len(fps_in))],
            "system": {"cpu_percent": 30.0, "memory_used": 4e9, "memory_total": 10e9}}


VIEWER = {"cameras": {"1": {"fps": 14.9}, "2": {"fps": 15.0}}, "latency_ms": {"p50": 31.0, "p95": 48.0},
          "frames": 3588, "dropped": 2}
DOCKER = [{"backend": (60.0, 600e6), "mediamtx": (8.0, 40e6), "publisher": (12.0, 80e6), "viewer": (10.0, 50e6)},
          {"backend": (64.0, 620e6), "mediamtx": (8.0, 40e6), "publisher": (14.0, 80e6), "viewer": (12.0, 50e6)}]


def test_a_level_is_summarised_from_its_samples():
    row = summarize(2, [system_sample([15.0, 14.0]), system_sample([15.0, 15.0], ffmpeg_cpu=22.0)], VIEWER, DOCKER)
    assert row == {
        "cameras": 2, "fps_in_mean": 14.75, "fps_in_min": 14.5, "fps_out_mean": 14.95,   # min: worst camera's average
        "latency_p50_ms": 31.0, "latency_p95_ms": 48.0, "dropped": 2,
        "cpu_backend_pct": 62.0, "cpu_ffmpeg_pct_per_camera": 21.0, "cpu_source_pct": 21.0, "cpu_viewer_pct": 11.0,
        "vm_cpu_pct": 30.0, "ram_backend_mb": 610.0, "rss_ffmpeg_mb_per_camera": 180.0, "vm_ram_used_gb": 4.0}


def test_breakpoint_is_when_cameras_get_less_than_80_percent_of_their_fps():
    assert not broke({"fps_in_mean": 12.0, "fps_out_mean": 12.5}, camera_fps=15, cell_fps=15)
    assert broke({"fps_in_mean": 11.9, "fps_out_mean": 15.0}, camera_fps=15, cell_fps=15)
    assert broke({"fps_in_mean": 15.0, "fps_out_mean": 11.0}, camera_fps=15, cell_fps=15)


def test_viewer_fps_is_judged_against_the_cell_fps_it_asked_for():
    assert not broke({"fps_in_mean": 15.0, "fps_out_mean": 9.0}, camera_fps=15, cell_fps=10)
    assert broke({"fps_in_mean": 15.0, "fps_out_mean": 7.9}, camera_fps=15, cell_fps=10)


def test_summary_table_has_a_row_per_level_and_marks_the_breakpoint():
    rows = [summarize(2, [system_sample([15.0, 15.0])], VIEWER, DOCKER),
            summarize(4, [system_sample([9.0, 10.0])], VIEWER, DOCKER)]
    table = markdown(rows, breakpoint=rows[1]["cameras"], camera_fps=15, cell_fps=15)
    lines = table.strip().splitlines()
    assert lines[0].startswith("| Camera | FPS nhận TB / min |")
    assert len(lines) == 4
    assert "**điểm gãy**" in lines[3] and "**điểm gãy**" not in lines[2]
