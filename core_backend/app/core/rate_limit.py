"""In-memory sliding-window authentication rate limiting with trusted-proxy IP resolution.

NOTE (Single-Process Limitation): This default limiter stores sliding-window
timestamps in process memory (`threading.Lock` + `deque`). It enforces limits
cleanly for single-worker uvicorn/FastAPI deployments and automated tests, but
in multi-worker or multi-instance production deployments each worker holds its
own counters; back this abstraction with a shared Redis store behind a reverse
proxy for cluster-wide enforcement.
"""

from __future__ import annotations

import hashlib
import ipaddress
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass

import jwt
from fastapi import HTTPException, Request, status

IPOrNet = (
    ipaddress.IPv4Address
    | ipaddress.IPv6Address
    | ipaddress.IPv4Network
    | ipaddress.IPv6Network
)


@dataclass(frozen=True)
class AuthRateLimitConfig:
    """Environment-driven authentication rate-limit configuration."""

    enabled: bool = True
    window_seconds: int = 60
    login_limit: int = 10
    register_limit: int = 8
    refresh_limit: int = 30
    trust_proxy_headers: bool = False
    trusted_proxy_ips: tuple[str, ...] = ("127.0.0.1", "::1")


def parse_trusted_proxies(raw: str | tuple[str, ...] | list[str]) -> list[IPOrNet]:
    """Parse configured trusted reverse-proxy IPs or CIDRs safely."""
    items = (
        raw.split(",")
        if isinstance(raw, str)
        else list(raw)
    )
    parsed: list[IPOrNet] = []
    for entry in items:
        cleaned = entry.strip()
        if not cleaned:
            continue
        try:
            if "/" in cleaned:
                parsed.append(ipaddress.ip_network(cleaned, strict=False))
            else:
                parsed.append(ipaddress.ip_address(cleaned))
        except ValueError as exc:
            raise ValueError(f"Invalid trusted proxy IP/CIDR entry: {cleaned}") from exc
    return parsed


def _is_trusted_proxy(peer_host: str, trusted: list[IPOrNet]) -> bool:
    try:
        peer_ip = ipaddress.ip_address(peer_host)
    except ValueError:
        return False
    for entry in trusted:
        if isinstance(entry, (ipaddress.IPv4Network, ipaddress.IPv6Network)):
            if peer_ip in entry:
                return True
        elif peer_ip == entry:
            return True
    return False


def resolve_client_ip(
    request: Request,
    *,
    trust_proxy_headers: bool = False,
    trusted_proxies: list[IPOrNet] | None = None,
) -> str:
    """Resolve client IP from socket peer, trusting X-Forwarded-For only from trusted proxies."""
    peer_host = request.client.host if request.client and request.client.host else "unknown"
    if not trust_proxy_headers or not trusted_proxies:
        return peer_host

    if not _is_trusted_proxy(peer_host, trusted_proxies):
        return peer_host

    xff = request.headers.get("X-Forwarded-For", "").strip()
    if not xff:
        return peer_host

    # Walk X-Forwarded-For from right to left and return the rightmost untrusted valid IP
    # so spoofed left-hand client headers cannot bypass rate limiting.
    hops = [part.strip() for part in xff.split(",") if part.strip()]
    for hop in reversed(hops):
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            continue
        if not _is_trusted_proxy(hop, trusted_proxies):
            return hop
    return peer_host


def _hash_subject(subject: str) -> str:
    return hashlib.sha256(subject.encode("utf-8")).hexdigest()[:16]


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window limiter keyed by opaque bucket strings."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(
        self,
        bucket_key: str,
        *,
        limit: int,
        window_seconds: int,
        now: float | None = None,
    ) -> int | None:
        """Record an attempt or return Retry-After seconds if the limit is exceeded."""
        ts = time.monotonic() if now is None else now
        cutoff = ts - window_seconds
        with self._lock:
            entries = self._buckets[bucket_key]
            while entries and entries[0] <= cutoff:
                entries.popleft()
            if len(entries) >= limit:
                retry_after = max(1, int(window_seconds - (ts - entries[0])) + 1)
                return retry_after
            entries.append(ts)
            if len(self._buckets) > 10000:
                self._prune_empty(cutoff)
            return None

    def _prune_empty(self, cutoff: float) -> None:
        stale_keys = [
            key
            for key, q in self._buckets.items()
            if not q or q[-1] <= cutoff
        ]
        for key in stale_keys:
            del self._buckets[key]


def enforce_auth_rate_limit(
    request: Request,
    *,
    action: str,
    subject: str | None = None,
) -> None:
    """Enforce environment-configured authentication rate limits with clinic-NAT safety."""
    cfg: AuthRateLimitConfig | None = getattr(
        request.app.state, "auth_rate_limit_config", None
    )
    limiter: SlidingWindowRateLimiter | None = getattr(
        request.app.state, "auth_rate_limiter", None
    )
    if cfg is None or limiter is None or not cfg.enabled:
        return

    trusted = parse_trusted_proxies(cfg.trusted_proxy_ips)
    client_ip = resolve_client_ip(
        request,
        trust_proxy_headers=cfg.trust_proxy_headers,
        trusted_proxies=trusted,
    )
    window = cfg.window_seconds

    if action == "login":
        # Scope login tightly to (client_ip, hashed_identifier) so a clinic NAT sharing
        # one public IP never blocks unrelated patients/staff logging into other accounts,
        # while applying a generous secondary per-IP burst cap.
        subject_hash = _hash_subject(subject or "anonymous")
        retry_after = limiter.check_and_record(
            f"login:{client_ip}:{subject_hash}",
            limit=cfg.login_limit,
            window_seconds=window,
        )
        if retry_after is None:
            retry_after = limiter.check_and_record(
                f"login-ip:{client_ip}",
                limit=max(cfg.login_limit * 6, 60),
                window_seconds=window,
            )
    elif action == "register":
        retry_after = limiter.check_and_record(
            f"register:{client_ip}",
            limit=cfg.register_limit,
            window_seconds=window,
        )
    elif action == "refresh":
        # Group refresh attempts by (client_ip, user_sub) when structurally a JWT so
        # refresh rotation cannot bypass per-session rate limits, without trusting it for auth.
        bucket_suffix = "invalid"
        if subject:
            try:
                unverified = jwt.decode(
                    subject,
                    options={"verify_signature": False, "verify_exp": False},
                )
                if isinstance(unverified, dict) and unverified.get("sub"):
                    bucket_suffix = _hash_subject(str(unverified["sub"]))
            except jwt.PyJWTError:
                bucket_suffix = "invalid"
        retry_after = limiter.check_and_record(
            f"refresh:{client_ip}:{bucket_suffix}",
            limit=cfg.refresh_limit,
            window_seconds=window,
        )
        if retry_after is None:
            retry_after = limiter.check_and_record(
                f"refresh-ip:{client_ip}",
                limit=max(cfg.refresh_limit * 4, 120),
                window_seconds=window,
            )
    else:
        return

    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication requests. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )
