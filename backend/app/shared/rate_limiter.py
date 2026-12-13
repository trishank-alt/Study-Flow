import time
import threading
from collections import deque
from typing import Dict, List, Optional, Tuple
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.shared.config import get_settings
from app.auth.security import decode_access_token
from app.shared.logger import logger


class RateLimitRule:
    """Represents a rate limit rule: max_requests allowed within window_seconds."""

    def __init__(self, max_requests: int, window_seconds: int, name: str = ""):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.name = name


class SlidingWindowRateLimiter:
    """
    Thread-safe in-memory sliding window rate limiter.
    Stores timestamps in deques per key and automatically purges expired entries.
    """

    def __init__(self):
        # Maps (key, rule_name) -> deque of timestamp floats
        self._history: Dict[Tuple[str, str], deque] = {}
        self._lock = threading.Lock()
        self._last_cleanup = time.time()
        self._cleanup_interval = 300  # Clean every 5 minutes

    def _cleanup(self, now: float):
        """Purge empty or stale entries to prevent memory growth."""
        if now - self._last_cleanup < self._cleanup_interval:
            return
        self._last_cleanup = now
        stale_keys = []
        for key_tuple, timestamps in self._history.items():
            if not timestamps:
                stale_keys.append(key_tuple)
        for key_tuple in stale_keys:
            self._history.pop(key_tuple, None)

    def reset(self):
        """Clear all rate limit histories (useful for testing)."""
        with self._lock:
            self._history.clear()

    def check_and_record(
        self, key: str, rules: List[RateLimitRule]
    ) -> Tuple[bool, int, int, int]:
        """
        Atomically checks if a key exceeds any of the provided rules.
        If allowed, records the request timestamp across all rules.

        Returns:
            (allowed: bool, retry_after: int, remaining: int, limit: int)
        """
        now = time.time()

        with self._lock:
            self._cleanup(now)

            # 1. Evaluate all rules first
            max_retry_after = 0
            min_remaining = float("inf")
            primary_limit = rules[0].max_requests if rules else 0

            for rule in rules:
                rule_key = (key, rule.name or f"{rule.max_requests}_{rule.window_seconds}")
                timestamps = self._history.setdefault(rule_key, deque())

                # Evict timestamps older than current window
                cutoff = now - rule.window_seconds
                while timestamps and timestamps[0] <= cutoff:
                    timestamps.popleft()

                count = len(timestamps)
                remaining = max(0, rule.max_requests - count)
                if remaining < min_remaining:
                    min_remaining = remaining
                    primary_limit = rule.max_requests

                if count >= rule.max_requests:
                    # Calculate retry-after based on oldest timestamp within the window
                    oldest = timestamps[0]
                    retry_after = int(oldest + rule.window_seconds - now) + 1
                    if retry_after > max_retry_after:
                        max_retry_after = max(1, retry_after)

            # If any rule was breached, reject without recording
            if max_retry_after > 0:
                return False, max_retry_after, 0, primary_limit

            # 2. All rules passed: record timestamp
            for rule in rules:
                rule_key = (key, rule.name or f"{rule.max_requests}_{rule.window_seconds}")
                self._history[rule_key].append(now)

            return True, 0, int(min_remaining) - 1 if min_remaining != float("inf") else 0, primary_limit


# Global rate limiter instance
limiter = SlidingWindowRateLimiter()

# Rate limit rule definitions
AUTH_HOURLY_RULE = RateLimitRule(max_requests=5000, window_seconds=3600, name="auth_hourly")
UNAUTH_BURST_RULE = RateLimitRule(max_requests=3, window_seconds=60, name="unauth_burst")
UNAUTH_HOURLY_RULE = RateLimitRule(max_requests=60, window_seconds=3600, name="unauth_hourly")
SEARCH_RULE = RateLimitRule(max_requests=30, window_seconds=60, name="search_per_min")

EXEMPT_PATHS = {
    "/api/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/favicon.ico",
}


def get_client_ip(request: Request) -> str:
    """Extract client IP, preferring X-Forwarded-For if behind a proxy."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


def get_authenticated_user_id(request: Request) -> Optional[int]:
    """Attempt to decode JWT token from Authorization header to identify user."""
    auth_header = request.headers.get("authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ", 1)[1].strip()
    try:
        settings = get_settings()
        payload = decode_access_token(token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        if payload and "sub" in payload:
            return int(payload["sub"])
    except Exception:
        return None
    return None


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware that enforces tier-based rate limits:
    - Authenticated users: 5000 requests / hour
    - Unauthenticated requests: 60 requests / hour AND max 3 requests / minute
    - Search API (/api/search): 30 requests / minute (authenticated users)
    """

    async def dispatch(self, request: Request, call_next):
        # 1. Exempt CORS preflights and system/health endpoints
        if request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path.rstrip("/")
        if not path:
            path = "/"

        if path in EXEMPT_PATHS or path.startswith(("/docs", "/redoc")):
            return await call_next(request)

        # 2. Resolve client identity
        user_id = get_authenticated_user_id(request)
        is_authenticated = user_id is not None
        client_ip = get_client_ip(request)

        # 3. Determine applicable rules and rate limit key
        # Check if this is a search endpoint
        is_search_endpoint = path.startswith("/api/search")

        if is_search_endpoint:
            if is_authenticated:
                key = f"user:{user_id}:search"
                rules = [SEARCH_RULE]
            else:
                # Unauthenticated search request will get unauth limits
                # (and subsequently 401 from route handler)
                key = f"ip:{client_ip}:unauth"
                rules = [UNAUTH_BURST_RULE, UNAUTH_HOURLY_RULE]
        elif is_authenticated:
            key = f"user:{user_id}"
            rules = [AUTH_HOURLY_RULE]
        else:
            key = f"ip:{client_ip}:unauth"
            rules = [UNAUTH_BURST_RULE, UNAUTH_HOURLY_RULE]

        # 4. Check rate limit
        allowed, retry_after, remaining, limit = limiter.check_and_record(key, rules)

        if not allowed:
            logger.warning(
                f"Rate limit exceeded for {key} on {request.method} {path}. Retry after {retry_after}s."
            )
            return JSONResponse(
                status_code=429,
                content={
                    "detail": f"Rate limit exceeded. Try again in {retry_after} seconds.",
                    "retry_after": retry_after,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(retry_after),
                },
            )

        # 5. Process request and attach rate limit headers
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, remaining))
        return response
