"""Basic SSRF guard. Production also needs allowlists and egress firewall rules."""

import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeTarget(ValueError):
    pass


def validate_public_http_url(url):
    """Permit HTTP(S) URLs resolving only to globally routable IP addresses."""
    if not isinstance(url, str) or len(url) > 2048:
        raise UnsafeTarget("URL must be a string no longer than 2048 characters")
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise UnsafeTarget("A valid http:// or https:// URL is required")
    if parsed.username or parsed.password:
        raise UnsafeTarget("Embedded URL credentials are not allowed")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "localhost.localdomain"}:
        raise UnsafeTarget("Localhost is not allowed")
    try:
        records = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise UnsafeTarget("Hostname could not be resolved") from exc
    if not records:
        raise UnsafeTarget("Hostname did not resolve")
    for record in records:
        if not ipaddress.ip_address(record[4][0]).is_global:
            raise UnsafeTarget("Private, loopback, link-local and non-public targets are blocked")
    return url.strip()
