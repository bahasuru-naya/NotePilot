import html
import ipaddress
import re
import socket
from typing import Optional
from urllib.parse import urlparse

import httpx


def is_safe_public_url(url: str) -> bool:
    """
    Validate that a URL uses http/https and does not target loopback,
    link-local, or private network addresses (SSRF protection).
    """
    try:
        parsed = urlparse(url)
    except Exception:
        return False

    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False

    hostname = parsed.hostname.lower()
    if hostname in {"localhost", "127.0.0.1", "::1", "0.0.0.0"} or hostname.endswith(".local"):
        return False

    try:
        ip = ipaddress.ip_address(hostname)
        return not (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
        )
    except ValueError:
        pass

    try:
        resolved = socket.getaddrinfo(hostname, None)
        for entry in resolved:
            addr = entry[4][0]
            ip = ipaddress.ip_address(addr)
            if (
                ip.is_private
                or ip.is_loopback
                or ip.is_link_local
                or ip.is_multicast
                or ip.is_reserved
            ):
                return False
    except socket.gaierror:
        # Unresolvable domain cannot be fetched safely
        return False

    return True


def sanitize_webpage_html(raw_html: str, max_chars: int = 2500) -> str:
    """Strip scripts/styles/tags and return clean plain text bounded by max_chars."""
    cleaned = re.sub(
        r"<(script|style|noscript|iframe|svg)[^>]*>.*?</\1>",
        " ",
        raw_html,
        flags=re.I | re.S,
    )
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_chars]


def wrap_untrusted_web_content(url: str, text: str) -> str:
    """Wrap retrieved webpage text in explicit untrusted-data delimiters."""
    safe_url = url.replace('"', "")
    return f'<untrusted_web_content source_url="{safe_url}">\n{text}\n</untrusted_web_content>'


async def fetch_webpage_excerpt(url: str, max_chars: int = 2000) -> Optional[str]:
    """Safely fetch and sanitize a public webpage, returning wrapped untrusted text."""
    if not is_safe_public_url(url):
        return None
    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
            resp = await client.get(
                url,
                headers={"User-Agent": "NotePilot-ResearchBot/1.0"},
            )
            if resp.status_code != 200:
                return None
            content_type = resp.headers.get("content-type", "")
            if "text/html" not in content_type and "text/plain" not in content_type:
                return None
            text = sanitize_webpage_html(resp.text, max_chars=max_chars)
            if not text:
                return None
            return wrap_untrusted_web_content(url, text)
    except httpx.HTTPError:
        return None
