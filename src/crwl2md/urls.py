from __future__ import annotations

import re
from urllib.parse import quote, urlsplit, urlunsplit

_DEFAULT_PORTS = {"http": "80", "https": "443"}
# Characters kept as is in a canonical path or query: RFC 3986 delimiters and existing `%XX` escapes. Everything else
# is percent-encoded, which covers what Chromium encodes (non-ASCII, spaces, quotes, `<`, `>`, and `'` in queries).
_CANONICAL_PATH_SAFE = "/%:@!$&'()*+,;="
_CANONICAL_QUERY_SAFE = "/%:@!$&()*+,;=?"
_PERCENT_ESCAPE_RE = re.compile(r"%[0-9a-f]{2}", re.IGNORECASE)


def _canonical_host(host: str) -> str:
    host = host.lower()
    if host.isascii():
        return host
    try:
        return host.encode("idna").decode("ascii")
    except UnicodeError:
        return host


def _canonical_component(component: str, safe: str) -> str:
    quoted = quote(component, safe=safe, errors="replace")
    return _PERCENT_ESCAPE_RE.sub(lambda match: match.group().upper(), quoted)


def canonicalize_url(url: str) -> str:
    """Return `url` in the form browsers report, so that differently written spellings of one URL compare equal.

    The host is lowercased (IDNs in Punycode), the default port and the fragment are dropped, and the path and query
    are percent-encoded with uppercase hex digits: `/ガイド`, `/%e3%82%ac%e3%82%a4%e3%83%89`, and Chromium's
    `page.url` all become `/%E3%82%AC%E3%82%A4%E3%83%89`.
    """
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    userinfo, at, hostport = parts.netloc.rpartition("@")
    if hostport.startswith("["):
        ipv6, bracket, port_part = hostport.partition("]")
        host = f"{ipv6.lower()}{bracket}"
        port = port_part.removeprefix(":")
    else:
        raw_host, _, port = hostport.partition(":")
        host = _canonical_host(raw_host)
    if port == _DEFAULT_PORTS.get(scheme):
        port = ""
    netloc = f"{userinfo}{at}{host}:{port}" if port else f"{userinfo}{at}{host}"
    path = _canonical_component(parts.path, _CANONICAL_PATH_SAFE) or ("/" if netloc else "")
    query = _canonical_component(parts.query, _CANONICAL_QUERY_SAFE)
    return urlunsplit((scheme, netloc, path, query, ""))
