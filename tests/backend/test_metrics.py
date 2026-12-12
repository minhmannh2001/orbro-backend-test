"""Metrics (issue 10): receive FPS on a sliding window and System latency percentiles, with a fake clock."""
from backend.metrics import LatencyStats, RateMeter


def test_rate_meter_counts_events_in_the_last_window():
    meter = RateMeter(window=2.0)
    for i in range(30):                   # 15 per second for 2 s
        meter.tick(i / 15)
    assert meter.rate(2.0) == 15
    assert meter.rate(3.0) == 7.5         # the last second had no events
    assert meter.rate(10.0) == 0


def test_rate_meter_with_less_history_than_the_window_does_not_underreport():
    meter = RateMeter(window=5.0, start=0.0)
    for i in range(10):
        meter.tick(i / 10)
    assert meter.rate(1.0) == 10


def test_latency_percentiles_over_recent_samples():
    stats = LatencyStats(keep=100)
    for ms in range(1, 201):              # only 101..200 are kept
        stats.add(ms)
    assert stats.summary() == {"p50": 150.5, "p95": 195.05, "n": 100}
    assert LatencyStats().summary() == {"p50": None, "p95": None, "n": 0}
