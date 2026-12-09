"""Attach a unique X-Request-ID to every request and response.

The id is a short random hex string. If the client already sent one,
we keep it. The id is available on request.state.request_id for logs
and error responses.
"""

import secrets

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


def _new_request_id() -> str:
    return secrets.token_hex(8)


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        incoming = request.headers.get("X-Request-ID")
        request_id = incoming if incoming and len(incoming) <= 64 else _new_request_id()
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
