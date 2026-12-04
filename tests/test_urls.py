from __future__ import annotations

import pytest

from crwl2md.urls import canonicalize_url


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
    ],
)
def test_canonicalize_url(url: str, expected: str):
    canonical = canonicalize_url(url)

    assert canonical == expected
    assert canonicalize_url(canonical) == canonical
