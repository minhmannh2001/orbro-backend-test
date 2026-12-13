"""Worker runs a real ffmpeg (lavfi testsrc input) and reports JPEGs and its exit."""
import asyncio
import os
import signal

from backend.worker import Worker

FPS = 10


def pattern(fps=FPS):
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-re", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30",
            "-vf", f"fps={fps}", "-c:v", "mjpeg", "-f", "image2pipe", "-"]


def test_frames_arrive_at_the_configured_rate():
    async def run():
        frames = []
        worker = Worker(pattern(), on_frame=lambda jpeg, frame_id, t: frames.append((jpeg, frame_id, t)))
        await worker.start()
        await asyncio.sleep(3)
        await worker.stop()
        return frames

    frames = asyncio.run(run())
    assert all(jpeg.startswith(b"\xff\xd8") and jpeg.endswith(b"\xff\xd9") for jpeg, _, _ in frames)
    assert [f[1] for f in frames] == list(range(1, len(frames) + 1)), "frame_id counts up from 1"
    times = [t for _, _, t in frames[5:]]  # skip ffmpeg start-up
    rate = (len(times) - 1) / (times[-1] - times[0])
    assert abs(rate - FPS) < 1.5, rate


def test_killed_process_reports_its_exit_code_once():
    async def run():
        exits, first = [], asyncio.Event()
        worker = Worker(pattern(), on_frame=lambda *a: first.set(), on_exit=lambda code, tail: exits.append(code))
        await worker.start()
        await asyncio.wait_for(first.wait(), 10)
        os.kill(worker.pid, signal.SIGKILL)
        await worker.stop()
        return exits

    assert asyncio.run(run()) == [-signal.SIGKILL]


def test_exit_reports_the_last_stderr_lines():
    async def run():
        done = asyncio.Event()
        result = {}

        def on_exit(code, tail):
            result.update(code=code, tail=tail)
            done.set()

        worker = Worker(["ffmpeg", "-hide_banner", "-i", "rtsp://127.0.0.1:1/none", "-f", "null", "-"],
                        on_frame=lambda *a: None, on_exit=on_exit)
        await worker.start()
        await asyncio.wait_for(done.wait(), 15)
        return result

    result = asyncio.run(run())
    assert result["code"] != 0
    assert any("Connection refused" in line for line in result["tail"]), result["tail"]


def test_ffmpeg_runs_at_lower_priority_than_the_backend():
    """When CPU is saturated (32 cameras), sending frames to viewers must win over decoding a little more."""
    import os
    import psutil

    async def scenario():
        worker = Worker(["sleep", "5"], on_frame=lambda *a: None)
        await worker.start()
        try:
            return psutil.Process(worker.pid).nice()
        finally:
            await worker.stop()

    assert asyncio.run(scenario()) == os.nice(0) + 5
