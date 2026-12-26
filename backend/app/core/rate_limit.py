"""Production-safe, pure-ASGI per-client IP sliding-window rate limiting."""

from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass
import ipaddress
import json
import math
import threading
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings
from app.core.exceptions import ErrorDetail, ErrorResponse


_EXEMPT_PATHS = frozenset({"/health", "/health/live"})


@dataclass(frozen=True)
class RateLimitDecision:
    """Result of evaluating a single incoming request against its bucket."""

    allowed: bool
    bucket: str
    limit: int
    remaining: int
    reset_epoch: int
    retry_after_seconds: int


def _parse_valid_ip(raw: str | None) -> str | None:
    """Return canonical IP address string if valid IPv4/IPv6, else None."""
    if not raw:
        return None
    candidate = raw.strip()
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def _parse_trusted_networks(
    cidrs: list[str],
) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """Compile configured CIDR strings into ipaddress network objects."""
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for raw in cidrs:
        networks.append(ipaddress.ip_network(raw, strict=False))
    return tuple(networks)


def resolve_client_ip(
    scope: Scope,
    *,
    trust_proxy_headers: bool,
    trusted_proxy_hops: int,
    trusted_proxy_networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = (),
) -> str:
    """Determine client IP safely without blindly trusting arbitrary forwarded headers."""
    client_tuple = scope.get("client")
    direct_host = client_tuple[0] if isinstance(client_tuple, (tuple, list)) and client_tuple else None
    direct_ip = _parse_valid_ip(direct_host)

    if not trust_proxy_headers:
        return direct_ip or (str(direct_host).strip() if direct_host else "unknown")

    if trusted_proxy_networks:
        if direct_ip is None:
            return "unknown"
        peer_obj = ipaddress.ip_address(direct_ip)
        if not any(peer_obj in network for network in trusted_proxy_networks):
            return direct_ip

    xff_values: list[str] = []
    for key, value in scope.get("headers", []):
        if key.lower() == b"x-forwarded-for":
            decoded = value.decode("latin-1", errors="ignore")
            for part in decoded.split(","):
                parsed = _parse_valid_ip(part)
                if parsed is not None:
                    xff_values.append(parsed)

    if xff_values:
        # Select right-to-left hop appended by trusted proxy infrastructure so spoofed
        # leftmost client-supplied X-Forwarded-For values cannot bypass rate limiting.
        hop_index = len(xff_values) - trusted_proxy_hops
        if hop_index >= 0:
            return xff_values[hop_index]
        return xff_values[0]

    return direct_ip or (str(direct_host).strip() if direct_host else "unknown")


def classify_rate_limit_bucket(
    *,
    method: str,
    path: str,
    api_v1_prefix: str,
) -> str | None:
    """Map HTTP method and normalized path to a rate-limit bucket, or None if exempt."""
    upper_method = method.upper()
    if upper_method == "OPTIONS":
        return None

    normalized_path = path.rstrip("/") or "/"
    if normalized_path in _EXEMPT_PATHS:
        return None

    prefix = api_v1_prefix.rstrip("/")
    assistant_path = f"{prefix}/assistant/chat"
    compute_paths = {
        f"{prefix}/cost-estimates",
        f"{prefix}/comparisons/facilities",
        f"{prefix}/navigation/specialty-recommendations",
        f"{prefix}/search/suggestions",
        f"{prefix}/meta/summary",
        f"{prefix}/reports/extract",
    }

    if upper_method == "POST" and normalized_path == assistant_path:
        return "assistant"
    if upper_method == "POST" and normalized_path == f"{prefix}/workspaces":
        return "compute"
    if normalized_path in compute_paths:
        return "compute"
    return "default"


class SlidingWindowRateLimiter:
    """Thread-safe, memory-bounded in-process sliding-window rate limiter."""

    def __init__(
        self,
        *,
        window_seconds: int = 60,
        default_limit: int = 60,
        compute_limit: int = 30,
        assistant_limit: int = 10,
        max_tracked_clients: int = 10000,
    ) -> None:
        self._window_seconds = window_seconds
        self._limits = {
            "default": default_limit,
            "compute": compute_limit,
            "assistant": assistant_limit,
        }
        self._max_tracked_clients = max_tracked_clients
        self._lock = threading.Lock()
        self._buckets: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()

    def _prune_stale_entries(self, now: float) -> None:
        cutoff = now - self._window_seconds
        stale_keys: list[tuple[str, str]] = []
        for key, timestamps in self._buckets.items():
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()
            if not timestamps:
                stale_keys.append(key)
        for key in stale_keys:
            self._buckets.pop(key, None)

    def check(self, *, bucket: str, client_key: str) -> RateLimitDecision:
        """Atomically record or reject one request for (bucket, client_key)."""
        limit = self._limits[bucket]
        now = time.monotonic()
        wall_now = time.time()
        cutoff = now - self._window_seconds
        key = (bucket, client_key)

        with self._lock:
            timestamps = self._buckets.get(key)
            if timestamps is None:
                if len(self._buckets) >= self._max_tracked_clients:
                    self._prune_stale_entries(now)
                while len(self._buckets) >= self._max_tracked_clients:
                    self._buckets.popitem(last=False)
                timestamps = deque()
                self._buckets[key] = timestamps
            else:
                self._buckets.move_to_end(key)

            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if len(timestamps) >= limit:
                oldest = timestamps[0]
                retry_after = max(1, math.ceil((oldest + self._window_seconds) - now))
                return RateLimitDecision(
                    allowed=False,
                    bucket=bucket,
                    limit=limit,
                    remaining=0,
                    reset_epoch=int(wall_now + retry_after),
                    retry_after_seconds=retry_after,
                )

            timestamps.append(now)
            remaining = max(0, limit - len(timestamps))
            oldest = timestamps[0]
            reset_seconds = max(1, math.ceil((oldest + self._window_seconds) - now))
            return RateLimitDecision(
                allowed=True,
                bucket=bucket,
                limit=limit,
                remaining=remaining,
                reset_epoch=int(wall_now + reset_seconds),
                retry_after_seconds=0,
            )

    def reset(self) -> None:
        """Clear all tracked client windows (intended for isolated automated tests)."""
        with self._lock:
            self._buckets.clear()

    @property
    def tracked_entry_count(self) -> int:
        """Current number of tracked (bucket, client_key) windows in memory."""
        with self._lock:
            return len(self._buckets)


class RateLimitMiddleware:
    """Pure ASGI middleware enforcing per-client IP limits with standardized 429 JSON."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        limiter: SlidingWindowRateLimiter,
        settings: Settings,
    ) -> None:
        self.app = app
        self._limiter = limiter
        self._enabled = settings.rate_limit_enabled
        self._window_seconds = settings.rate_limit_window_seconds
        self._api_v1_prefix = settings.api_v1_prefix
        self._trust_proxy_headers = settings.rate_limit_trust_proxy_headers
        self._trusted_proxy_hops = settings.rate_limit_trusted_proxy_hops
        cidrs = (
            list(settings.rate_limit_trusted_proxy_cidrs)
            if isinstance(settings.rate_limit_trusted_proxy_cidrs, list)
            else []
        )
        self._trusted_proxy_networks = _parse_trusted_networks(cidrs)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._enabled or scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        bucket = classify_rate_limit_bucket(
            method=str(scope.get("method", "GET")),
            path=str(scope.get("path", "")),
            api_v1_prefix=self._api_v1_prefix,
        )
        if bucket is None:
            await self.app(scope, receive, send)
            return

        client_ip = resolve_client_ip(
            scope,
            trust_proxy_headers=self._trust_proxy_headers,
            trusted_proxy_hops=self._trusted_proxy_hops,
            trusted_proxy_networks=self._trusted_proxy_networks,
        )
        decision = self._limiter.check(bucket=bucket, client_key=client_ip)

        rate_headers: list[tuple[bytes, bytes]] = [
            (b"x-ratelimit-limit", str(decision.limit).encode("ascii")),
            (b"x-ratelimit-remaining", str(decision.remaining).encode("ascii")),
            (b"x-ratelimit-reset", str(decision.reset_epoch).encode("ascii")),
        ]

        if not decision.allowed:
            state = scope.get("state") or {}
            request_id = state.get("request_id")
            if not isinstance(request_id, str) or not request_id:
                request_id = f"req_{uuid.uuid4().hex[:12]}"

            payload = ErrorResponse(
                error=ErrorDetail(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many requests. Please retry after the rate-limit window resets.",
                    details={
                        "limit": decision.limit,
                        "window_seconds": self._window_seconds,
                        "retry_after_seconds": decision.retry_after_seconds,
                    },
                    request_id=request_id,
                )
            )
            body = json.dumps(payload.model_dump()).encode("utf-8")
            response_headers = [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"retry-after", str(decision.retry_after_seconds).encode("ascii")),
                (b"x-request-id", request_id.encode("ascii")),
                *rate_headers,
            ]
            await send(
                {
                    "type": "http.response.start",
                    "status": 429,
                    "headers": response_headers,
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend(rate_headers)
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)
