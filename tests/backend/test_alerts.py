"""AlertGate (issue 08): which incidents become an alert. Events are always recorded; only alerts are limited."""
from backend.events import AlertGate


def test_flapping_camera_alerts_at_most_once_per_cooldown():
    gate = AlertGate(cooldown=60, burst=3, window=10)
    decisions = [gate.decide(1, t) for t in range(0, 120, 5)]      # an incident every 5 s for 2 minutes
    assert decisions.count("alert") == 2
    assert decisions[0] == "alert" and decisions[12] == "alert"     # t=0 and t=60
    assert set(decisions) == {"alert", None}


def test_many_cameras_at_once_give_a_few_alerts_and_the_rest_grouped():
    gate = AlertGate(cooldown=60, burst=3, window=10)
    decisions = [gate.decide(camera, 100.0 + camera * 0.01) for camera in range(32)]
    assert decisions[:3] == ["alert"] * 3
    assert decisions[3:] == ["grouped"] * 29


def test_alerts_resume_after_the_burst_window():
    gate = AlertGate(cooldown=60, burst=3, window=10)
    for camera in range(5):
        gate.decide(camera, 0.0)
    assert gate.decide(10, 5.0) == "grouped"
    assert gate.decide(11, 10.5) == "alert"
