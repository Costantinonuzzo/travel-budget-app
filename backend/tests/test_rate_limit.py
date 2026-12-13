import pytest

from app.core.exceptions import AppError
from app.core.passwords import password_problems
from app.core.rate_limit import SlidingWindowRateLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_sliding_window_blocks_then_recovers() -> None:
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter("t", limit=3, window_seconds=60, clock=clock)
    for _ in range(3):
        limiter.hit("ip")

    with pytest.raises(AppError) as exc_info:
        limiter.hit("ip")
    assert exc_info.value.status_code == 429
    assert exc_info.value.headers == {"Retry-After": "60"}

    limiter.hit("altro-ip")  # le chiavi sono indipendenti

    clock.now += 60
    limiter.hit("ip")  # la finestra è scorsa


def test_password_policy_accepts_long_passphrases() -> None:
    assert password_problems("tre gatti sul tetto di Lisbona", "marco@example.com") == []
