"""Rate limiting in memoria a finestra scorrevole.

Sufficiente per la v0.1 (un solo processo). Con più worker o istanze andrà spostato
su Redis (previsto in v1.0), mantenendo la stessa interfaccia.
"""

import math
import time
from collections import deque
from collections.abc import Callable

from fastapi import Request, status

from app.core.exceptions import AppError


class SlidingWindowRateLimiter:
    def __init__(
        self,
        name: str,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.name = name
        self.limit = limit
        self.window_seconds = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def hit(self, key: str) -> None:
        """Registra un tentativo; solleva 429 RATE_LIMITED se la soglia è superata."""
        now = self._clock()
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - self.window_seconds:
            hits.popleft()
        if len(hits) >= self.limit:
            retry_after = max(1, math.ceil(hits[0] + self.window_seconds - now))
            raise AppError(
                "RATE_LIMITED",
                "Troppi tentativi. Riprova tra poco.",
                status.HTTP_429_TOO_MANY_REQUESTS,
                {"retry_after_seconds": retry_after},
                headers={"Retry-After": str(retry_after)},
            )
        hits.append(now)
        self._prune(now)

    def _prune(self, now: float) -> None:
        # Evita che il dizionario cresca senza limiti con chiavi ormai inattive
        if len(self._hits) < 10_000:
            return
        cutoff = now - self.window_seconds
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= cutoff]:
            del self._hits[key]

    def reset(self) -> None:
        self._hits.clear()


def client_ip(request: Request) -> str:
    # Dietro un reverse proxy avviare uvicorn con --proxy-headers e --forwarded-allow-ips
    return request.client.host if request.client else "unknown"


login_per_account = SlidingWindowRateLimiter("login_account", limit=10, window_seconds=15 * 60)
login_per_ip = SlidingWindowRateLimiter("login_ip", limit=50, window_seconds=15 * 60)
register_per_ip = SlidingWindowRateLimiter("register_ip", limit=10, window_seconds=60 * 60)
refresh_per_ip = SlidingWindowRateLimiter("refresh_ip", limit=120, window_seconds=5 * 60)
# Anteprima e ingresso tramite invito: frena chi prova codici a caso
invite_per_ip = SlidingWindowRateLimiter("invite_ip", limit=60, window_seconds=5 * 60)

ALL_LIMITERS = (login_per_account, login_per_ip, register_per_ip, refresh_per_ip, invite_per_ip)


def reset_all_limiters() -> None:
    for limiter in ALL_LIMITERS:
        limiter.reset()
