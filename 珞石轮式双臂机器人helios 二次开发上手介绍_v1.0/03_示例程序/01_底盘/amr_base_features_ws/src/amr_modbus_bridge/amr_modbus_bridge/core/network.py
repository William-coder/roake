"""Network binding and control-token validation shared by runtime services."""

from __future__ import annotations

import ipaddress
import re


CONTROL_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9._~-]{8,256}")


def is_loopback_host(host: str) -> bool:
    normalized = str(host).strip().lower().rstrip(".")
    if normalized == "localhost":
        return True
    if normalized.startswith("[") and normalized.endswith("]"):
        normalized = normalized[1:-1]
    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


def validate_control_listener(
    host: str,
    token: str,
    *,
    allow_unauthenticated_remote: bool = False,
) -> None:
    if token and CONTROL_TOKEN_PATTERN.fullmatch(token) is None:
        raise ValueError("control token must be 8-256 URL-safe characters")
    if (
        not is_loopback_host(host)
        and not token
        and not allow_unauthenticated_remote
    ):
        raise ValueError(
            "refusing unauthenticated control listener on a non-loopback interface"
        )
