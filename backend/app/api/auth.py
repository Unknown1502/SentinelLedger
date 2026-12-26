"""Bearer tokens, roles and per-caller rate limits (SEC-001..003, SEC-012)."""
import hmac
import time
from collections import deque
from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.errors import ApiError

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Actor:
    name: str
    role: str


class RateLimiter:
    """Rolling one-minute window, held in this process."""

    def __init__(self, per_minute: int):
        self.per_minute, self.hits = per_minute, {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        if len(self.hits) > 10_000:
            self.hits = {k: q for k, q in self.hits.items() if q and q[-1] > now - 60}
        window = self.hits.setdefault(key, deque())
        while window and window[0] <= now - 60:
            window.popleft()
        if len(window) >= self.per_minute:
            return False
        window.append(now)
        return True


def require(*roles: str):
    async def dependency(request: Request,
                         credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Actor:
        state = request.app.state.sentinel
        supplied = credentials.credentials.encode() if credentials else b""
        actor = None
        for name, role, token in state.tokens:  # compare against every token: no early exit
            if hmac.compare_digest(token.encode(), supplied):
                actor = Actor(name, role)
        slow_down = ApiError(429, "rate limit exceeded", {"Retry-After": "60"})
        if actor is None:
            client = request.client.host if request.client else "unknown"
            if not state.limiter.allow(f"denied:{client}"):
                raise slow_down
            raise ApiError(401, "a valid bearer token is required", {"WWW-Authenticate": "Bearer"})
        if not state.limiter.allow(f"actor:{actor.name}"):
            raise slow_down
        if actor.role not in roles:
            raise ApiError(403, f"role '{actor.role}' may not perform this action")
        return actor

    return dependency


read_access = require("viewer", "analyst", "admin")
