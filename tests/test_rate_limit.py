from backend.rate_limit import RateLimiter


def test_window_resets():
    time = [0.0]
    limiter = RateLimiter(1, window_seconds=60, clock=lambda: time[0])
    assert limiter.allow("a") is True
    assert limiter.allow("a") is False
    assert limiter.allow("b") is True
    time[0] = 61
    assert limiter.allow("a") is True
