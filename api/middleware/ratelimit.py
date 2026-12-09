"""In-memory per-API-key rate limit, in requests per 60 seconds.

Only requests that carry an X-API-Key are counted and limited. Public
endpoints like /healthz and /docs are not touched. The window resets
when the server restarts: this is enough for v1. A shared Redis store
would be needed for multi-process deployment.
"""

import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from core.config import settings

WINDOW_SECONDS = 60.0


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limit_per_minute: int | None = None) -> None:
        super().__init__(app)
        self._limit = limit_per_minute or settings.rate_limit_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _is_over_limit(self, key: str, now: float) -> bool:
        bucket = self._hits[key]
        cutoff = now - WINDOW_SECONDS
        while bucket and bucket[0] < cutoff:
            bucket.popleft()

        if len(bucket) >= self._limit:
            return True

        bucket.append(now)
        return False

    async def dispatch(self, request: Request, call_next):
        api_key = request.headers.get("X-API-Key")
        if not api_key:
            return await call_next(request)

        if self._is_over_limit(api_key, time.monotonic()):
            request_id = getattr(request.state, "request_id", None)
            return JSONResponse(
                status_code=429,
                content={
                    "detail": f"Rate limit of {self._limit} requests per minute exceeded.",
                    "request_id": request_id,
                },
                headers={"Retry-After": "60"},
            )

        return await call_next(request)
