from __future__ import annotations

import re
from urllib.parse import quote, unquote, urlsplit, urlunsplit

_DEFAULT_PORTS = {"http": "80", "https": "443"}
# Characters kept as is in a canonical path or query: RFC 3986 delimiters and existing `%XX` escapes. Everything else
# is percent-encoded, which covers what Chromium encodes (non-ASCII, spaces, quotes, `<`, `>`, and `'` in queries).
_CANONICAL_PATH_SAFE = "/%:@!$&'()*+,;="
_CANONICAL_QUERY_SAFE = "/%:@!$&()*+,;=?"
# A pattern cannot tell its path from its query because `?` may be a glob wildcard, so it keeps both sets as is.
_CANONICAL_PATTERN_SAFE = "/%:@!$&'()*+,;=?"
_PERCENT_ESCAPE_RE = re.compile(r"%[0-9a-f]{2}", re.IGNORECASE)
_NON_ASCII_ESCAPES_RE = re.compile(r"(?:%[89A-F][0-9A-F])+")


def _remove_dot_segments(path: str) -> str:
    # RFC 3986 section 5.2.4, as browsers resolve `/docs/x/../y` to `/docs/y`.
    if not path.startswith("/"):
        return path
    segments = path.split("/")
    if "." not in segments and ".." not in segments:
        return path
    resolved: list[str] = []
    for segment in segments:
        if segment == "..":
            if len(resolved) > 1:
                resolved.pop()
        elif segment != ".":
            resolved.append(segment)
    if segments[-1] in (".", ".."):
        resolved.append("")
    return "/".join(resolved) if len(resolved) > 1 else "/"


def _split_host_port(hostport: str) -> tuple[str, str]:
    if hostport.startswith("["):
        ipv6, bracket, port_part = hostport.partition("]")
        return f"{ipv6}{bracket}", port_part.removeprefix(":")
    host, _, port = hostport.partition(":")
    return host, port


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

    The host is lowercased (IDNs in Punycode), the default port, dot segments, and the fragment are dropped, and the
    path and query are percent-encoded with uppercase hex digits: `/ガイド`, `/%e3%82%ac%e3%82%a4%e3%83%89`, and
    Chromium's `page.url` all become `/%E3%82%AC%E3%82%A4%E3%83%89`.
    """
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    userinfo, at, hostport = parts.netloc.rpartition("@")
    raw_host, port = _split_host_port(hostport)
    host = raw_host.lower() if raw_host.startswith("[") else _canonical_host(raw_host)
    if port == _DEFAULT_PORTS.get(scheme):
        port = ""
    netloc = f"{userinfo}{at}{host}:{port}" if port else f"{userinfo}{at}{host}"
    path = _canonical_component(_remove_dot_segments(parts.path), _CANONICAL_PATH_SAFE) or ("/" if netloc else "")
    query = _canonical_component(parts.query, _CANONICAL_QUERY_SAFE)
    return urlunsplit((scheme, netloc, path, query, ""))


def url_host(canonical_url: str) -> str:
    """Return the `host[:port]` of a canonical URL; the port appears only when it is not the scheme's default."""
    return urlsplit(canonical_url).netloc.rpartition("@")[2]


def _canonical_pattern_authority(scheme: str, authority: str) -> str:
    userinfo, at, hostport = authority.rpartition("@")
    host, port = _split_host_port(hostport)
    if port == _DEFAULT_PORTS.get(scheme.lower()):
        port = ""
    # Labels are converted one by one so that a wildcard host such as `*.日本語.jp` still gets its Punycode labels.
    labels = (label if "*" in label or "?" in label else _canonical_host(label) for label in host.split("."))
    resolved = ".".join(labels).lower()
    return f"{userinfo}{at}{resolved}:{port}" if port else f"{userinfo}{at}{resolved}"


def canonicalize_url_pattern(pattern: str) -> str:
    """Spell a glob or substring URL pattern the way `canonicalize_url` spells URLs, keeping `*` and `?` as is."""
    scheme, separator, rest = pattern.partition("://")
    if not separator:
        return _canonical_component(pattern, _CANONICAL_PATTERN_SAFE)
    authority, slash, tail = rest.partition("/")
    authority = _canonical_pattern_authority(scheme, authority)
    return f"{scheme.lower()}://{authority}{slash}{_canonical_component(tail, _CANONICAL_PATTERN_SAFE)}"


def _decode_non_ascii(match: re.Match[str]) -> str:
    try:
        return unquote(match.group(), errors="strict")
    except UnicodeDecodeError:
        return match.group()


def readable_url(canonical_url: str) -> str:
    """Return a canonical URL with its IDN host and non-ASCII characters decoded, keeping ASCII escapes like `%2F`."""
    parts = urlsplit(canonical_url)
    userinfo, at, hostport = parts.netloc.rpartition("@")
    host, port = _split_host_port(hostport)
    labels: list[str] = []
    for label in host.split("."):
        try:
            labels.append(label.encode("ascii").decode("idna") if label.startswith("xn--") else label)
        except UnicodeError:
            labels.append(label)
    decoded_host = ".".join(labels)
    netloc = f"{userinfo}{at}{decoded_host}:{port}" if port else f"{userinfo}{at}{decoded_host}"
    path = _NON_ASCII_ESCAPES_RE.sub(_decode_non_ascii, parts.path)
    query = _NON_ASCII_ESCAPES_RE.sub(_decode_non_ascii, parts.query)
    return urlunsplit((parts.scheme, netloc, path, query, parts.fragment))
