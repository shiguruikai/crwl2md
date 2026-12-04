from __future__ import annotations

import pytest

from crwl2md.urls import canonicalize_url, canonicalize_url_pattern, readable_url, url_host


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "https://Example.COM:443/ガイド/はじめに?q=あ#frag",
            "https://example.com/%E3%82%AC%E3%82%A4%E3%83%89/%E3%81%AF%E3%81%98%E3%82%81%E3%81%AB?q=%E3%81%82",
        ),
        ("https://example.com/%e3%82%ac/a%2fb", "https://example.com/%E3%82%AC/a%2Fb"),
        ("https://example.com/a b/\"x\"/<y>?k='v'", "https://example.com/a%20b/%22x%22/%3Cy%3E?k=%27v%27"),
        ("https://example.com/a;b/c:d@e?x=1&y=a+b", "https://example.com/a;b/c:d@e?x=1&y=a+b"),
        ("https://日本語.jp/docs", "https://xn--wgv71a119e.jp/docs"),
        ("http://[::1]:80/x", "http://[::1]/x"),
        ("http://localhost:8080", "http://localhost:8080/"),
        ("https://example.com/docs/x/../../private", "https://example.com/private"),
        ("https://example.com/a/./b/.", "https://example.com/a/b/"),
        ("https://example.com/../..", "https://example.com/"),
        ("./a", "./a"),
        ("../a", "../a"),
        ("a/../b", "a/../b"),
    ],
)
def test_canonicalize_url(url: str, expected: str):
    canonical = canonicalize_url(url)

    assert canonical == expected
    assert canonicalize_url(canonical) == canonical


@pytest.mark.parametrize(
    ("pattern", "expected"),
    [
        ("https://Example.COM:443/docs/**", "https://example.com/docs/**"),
        ("http://localhost:3000/a b/*", "http://localhost:3000/a%20b/*"),
        ("https://*.日本語.jp:443/**", "https://*.xn--wgv71a119e.jp/**"),
        ("/%e3%82%ac/はじめに?.html", "/%E3%82%AC/%E3%81%AF%E3%81%98%E3%82%81%E3%81%AB?.html"),
        ("changelog", "changelog"),
        ("ガイド", "%E3%82%AC%E3%82%A4%E3%83%89"),
    ],
)
def test_canonicalize_url_pattern_spells_patterns_like_canonical_urls(pattern: str, expected: str):
    canonical = canonicalize_url_pattern(pattern)

    assert canonical == expected


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "https://xn--wgv71a119e.jp/%E3%82%AC/v1%2Fbeta%20x?q=%E3%81%82",
            "https://日本語.jp/ガ/v1%2Fbeta%20x?q=あ",
        ),
        ("https://example.xn--q9jyb4c:8443/docs", "https://example.みんな:8443/docs"),
        ("http://[::1]:8080/%E3%81%82", "http://[::1]:8080/あ"),
    ],
)
def test_readable_url_decodes_idn_hosts_and_non_ascii_but_keeps_ascii_escapes(url: str, expected: str):
    readable = readable_url(url)

    assert readable == expected


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://example.com/x", "example.com"),
        ("https://user:pass@example.com:8443/x", "example.com:8443"),
        ("http://[::1]:8080/", "[::1]:8080"),
    ],
)
def test_url_host_keeps_non_default_ports_and_drops_userinfo(url: str, expected: str):
    host = url_host(url)

    assert host == expected
