"""CellPacer decides, at each tick, whether a cell should be sent the camera's latest frame (fake clock)."""
from backend.hub import Frame
from backend.pacer import CellPacer


def run(pacer, camera_fps=15, source_fps=None, seconds=2.0, tick=0.01):
    """Simulate the delivery tick loop. Returns the times at which a frame was taken."""
    taken, t = [], 0.0
    while t < seconds:
        frame = Frame(b"jpeg", frame_id=int(t * camera_fps) + 1, t_recv=t, camera_fps=camera_fps, source_fps=source_fps)
        if pacer.take(t, frame):
            taken.append(t)
        t = round(t + tick, 6)
    return taken


def test_sends_at_the_requested_rate_when_the_camera_is_faster():
    taken = run(CellPacer(5))
    assert 9 <= len(taken) <= 11, taken
    gaps = [b - a for a, b in zip(taken, taken[1:])]
    assert all(0.18 <= g <= 0.22 for g in gaps), gaps


def test_never_takes_the_same_frame_twice_when_the_cell_asks_for_more_than_the_camera_gives():
    pacer, frame = CellPacer(30), Frame(b"jpeg", frame_id=7, t_recv=0, camera_fps=15)
    assert pacer.take(0.0, frame) is True
    assert [pacer.take(t / 100, frame) for t in range(1, 50)] == [False] * 49


def test_cell_gets_every_new_frame_of_a_slower_camera_and_no_more():
    taken = run(CellPacer(25), camera_fps=15)
    assert 29 <= len(taken) <= 31, len(taken)


def test_effective_fps_is_the_smallest_of_cell_camera_and_source():
    frame = lambda cam, src=None: Frame(b"", 1, 0, camera_fps=cam, source_fps=src)
    assert CellPacer(25).effective(frame(15)) == 15
    assert CellPacer(5).effective(frame(15)) == 5
    assert CellPacer(25).effective(frame(30, 24.0)) == 24.0
    assert CellPacer(25).effective(frame(None)) == 25, "camera FPS unknown: the cell's request stands"
