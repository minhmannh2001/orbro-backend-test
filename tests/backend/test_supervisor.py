"""Camera Supervisor core (issue 07): a pure state machine driven by a fake clock.
One test per row of the transition table in PRD module 7."""
from backend.supervisor import State, Supervisor, Timing

T = Timing(t_startup=10, t_run_min=3, t_run_frames=5, backoff_min=1, backoff_max=30, jitter=0.2, stable=30)


def started(fps=15, now=0.0):
    return Supervisor(fps, T, now=now, rng=lambda: 0.5)  # rng 0.5 = no jitter


def test_connecting_becomes_connected_on_first_frame_and_uptime_starts():
    s = started()
    assert s.state == State.CONNECTING
    assert s.handle("frame", 2.0) == []
    assert s.state == State.CONNECTED
    assert s.uptime(7.0) == 5.0


def test_connecting_without_a_frame_for_t_startup_is_an_incident():
    s = started()
    assert s.handle("tick", 9.5) == []
    assert s.handle("tick", 10.5) == ["kill", "incident"]
    assert s.state == State.LOST


def test_connecting_worker_exit_is_an_incident():
    s = started()
    assert s.handle("exit", 1.0) == ["kill", "incident"]
    assert s.state == State.LOST and s.since == 1.0


def connected(fps=15, at=1.0):
    s = started(fps)
    s.handle("frame", at)
    return s


def test_hung_decoder_no_frame_for_t_run_is_an_incident_and_uptime_resets():
    s = connected(fps=15)                 # T_run = max(3, 5/15) = 3
    s.handle("frame", 5.0)
    assert s.handle("tick", 7.9) == []    # 2.9 s since the last frame: still fine
    assert s.handle("tick", 8.1) == ["kill", "incident"]
    assert s.state == State.LOST and s.uptime(8.1) == 0


def test_t_run_grows_for_slow_cameras():
    s = connected(fps=1)                  # T_run = max(3, 5/1) = 5
    assert s.handle("tick", 5.5) == []
    assert s.handle("tick", 6.5) == ["kill", "incident"]


def test_connected_worker_exit_is_an_incident():
    s = connected()
    assert s.handle("exit", 4.0) == ["kill", "incident"]
    assert s.state == State.LOST


def lost(at=4.0):
    s = connected()
    s.handle("exit", at)
    return s


def test_lost_retries_when_backoff_expires_and_counts_a_reconnect():
    s = lost(at=4.0)                      # first backoff = 1 s
    assert s.handle("tick", 4.9) == []
    assert s.handle("tick", 5.1) == ["start", "reconnect"]
    assert s.state == State.RECONNECTING


def test_lost_ignores_frames_and_exits_from_the_killed_worker():
    s = lost(at=4.0)
    assert s.handle("frame", 4.2) == [] and s.handle("exit", 4.3) == []
    assert s.state == State.LOST


def test_reconnecting_becomes_connected_on_first_frame():
    s = lost(at=4.0)
    s.handle("tick", 5.1)
    assert s.handle("frame", 6.0) == []
    assert s.state == State.CONNECTED and s.uptime(8.0) == 2.0


def test_reconnecting_fails_on_exit_or_t_startup_and_backoff_grows():
    s = lost(at=4.0)
    s.handle("tick", 5.1)                 # retry 1
    assert s.handle("exit", 6.0) == ["kill", "incident"]
    assert s.state == State.LOST
    assert s.handle("tick", 7.9) == []    # backoff now 2 s
    assert s.handle("tick", 8.1) == ["start", "reconnect"]
    assert s.handle("tick", 18.0) == []
    assert s.handle("tick", 18.2) == ["kill", "incident"]   # T_startup = 10 s
    assert s.backoff == 4


def fail_retries(s, now, times):
    """Let `times` retries fail by worker exit; returns the clock and the waits seen."""
    waits = []
    for _ in range(times):
        lost_at = now
        while s.handle("tick", now) != ["start", "reconnect"]:
            now += 0.01
        waits.append(round(now - lost_at, 1))
        now += 0.1
        s.handle("exit", now)
    return now, waits


def test_backoff_doubles_up_to_the_cap():
    s = lost(at=0.0)
    _, waits = fail_retries(s, 0.0, 8)
    assert waits == [1, 2, 4, 8, 16, 30, 30, 30]


def test_jitter_stays_within_20_percent():
    for r in (0.0, 0.25, 0.999):
        s = Supervisor(15, T, now=0.0, rng=lambda: r)
        s.handle("frame", 0.0)
        s.handle("exit", 0.0)
        for _ in range(4):
            _, [wait] = fail_retries(s, s.since, 1)
        assert 0.8 * 8 - 0.02 <= wait <= 1.2 * 8 + 0.02, (r, wait)   # 4th wait is nominally 8 s


def test_backoff_resets_after_30_s_of_stable_connection():
    s = lost(at=0.0)
    now, _ = fail_retries(s, 0.0, 3)      # backoff now 8
    while s.handle("tick", now) != ["start", "reconnect"]:
        now += 0.01
    s.handle("frame", now)
    for _ in range(int(31 / 0.5)):        # 31 s of frames and ticks
        now += 0.5
        s.handle("frame", now), s.handle("tick", now)
    s.handle("exit", now)
    _, waits = fail_retries(s, now, 1)
    assert waits == [1]


def test_a_short_lived_reconnect_does_not_reset_backoff():
    s = lost(at=0.0)
    now, _ = fail_retries(s, 0.0, 3)      # backoff now 8
    while s.handle("tick", now) != ["start", "reconnect"]:
        now += 0.01
    s.handle("frame", now)
    s.handle("exit", now + 5)
    _, waits = fail_retries(s, now + 5, 1)
    assert waits == [8]


def test_config_change_restarts_without_incident_or_reconnect_and_resets_uptime():
    s = connected(at=1.0)
    s.handle("frame", 9.0)
    assert s.uptime(9.0) == 8.0
    assert s.handle("config", 9.0) == ["kill", "start"]
    assert s.state == State.CONNECTING and s.uptime(9.5) == 0


def test_config_change_while_lost_restarts_now_without_counting():
    s = lost(at=4.0)
    assert s.handle("config", 4.2) == ["kill", "start"]
    assert s.state == State.CONNECTING


def test_config_change_uses_the_new_camera_fps():
    s = connected(fps=15, at=1.0)
    s.handle("config", 1.0, fps=1)        # T_run becomes 5 s
    s.handle("frame", 2.0)
    assert s.handle("tick", 6.5) == []


def test_disable_stops_from_any_state_and_enable_starts_connecting():
    for s in (started(), connected(), lost()):
        assert s.handle("disable", 20.0) == ["kill"]
        assert s.state == State.DISABLED
        assert s.handle("tick", 100.0) == [] and s.handle("exit", 100.0) == []
        assert s.handle("config", 100.0) == []         # disabled: nothing to restart
        assert s.handle("enable", 101.0) == ["start"]
        assert s.state == State.CONNECTING and s.since == 101.0


def test_each_transition_says_why_it_happened():
    s = started()
    s.handle("tick", 10.5)
    assert s.reason == "no first frame within 10 s"
    s.handle("tick", 12.0)
    assert s.reason == "retry after 1.0 s backoff"
    s.handle("frame", 13.0)
    assert s.reason == "first frame"
    s.handle("tick", 16.5)
    assert s.reason == "no frame for 3.5 s"
    s.handle("tick", 18.0)
    s.handle("exit", 19.0)
    assert s.reason == "worker exited"
    s.handle("config", 20.0)
    assert s.reason == "configuration changed"
    s.handle("disable", 21.0)
    assert s.reason == "disabled"
    s.handle("enable", 22.0)
    assert s.reason == "enabled"
