from __future__ import annotations

from crwl2md.extractors import (
    extract_markdown,
    extract_page_metadata,
    extract_sidebar_links,
)
from crwl2md.site_builder import rewrite_markdown_links

SAMPLE_DOCUSAURUS_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Getting Started | Example Docs</title>
  <meta name="description" content="Learn how to install and configure Example SDK in minutes." />
</head>
<body>
  <header role="banner">
    <nav><a href="/">Home</a><a href="/docs/">Docs</a></nav>
  </header>
  <div class="layout">
    <aside class="sidebar">
      <nav aria-label="Docs sidebar">
        <a href="/docs/intro">Introduction</a>
        <a href="/docs/sdk/getting-started">Getting Started</a>
        <a href="/docs/sdk/actions">Actions</a>
        <a href="https://external.example.org/blog">External Blog</a>
      </nav>
    </aside>
    <main>
      <nav aria-label="Breadcrumbs" class="breadcrumbs">
        <a href="/">Home</a> / <a href="/docs/sdk/">SDK</a> / Getting Started
      </nav>
      <article>
        <header>
          <h1>Getting Started<a class="hash-link" href="#getting-started">\u200b</a></h1>
        </header>
        <p>Install the CLI and run your first <strong>project</strong>.</p>
        <h2>Installation<a class="hash-link" href="#installation">\u200b</a></h2>
        <div class="language-bash">
          <pre><code class="language-bash">uv add crwl2md
uv run crwl2md --help</code></pre>
          <button type="button">Copy</button>
        </div>
        <table>
          <thead><tr><th>Option</th><th>Default</th></tr></thead>
          <tbody><tr><td><code>--method</code></td><td>dom-markdownify</td></tr></tbody>
        </table>
      </article>
      <div class="table-of-contents">
        <a href="#installation">Installation</a>
      </div>
      <a class="theme-edit-this-page" href="https://github.com/org/repo/edit/main/doc.md">Edit this page</a>
      <nav class="pagination-nav">
        <a href="/docs/intro">Previous Introduction</a>
        <a href="/docs/sdk/actions">Next Actions</a>
      </nav>
    </main>
  </div>
  <footer>Copyright 2026 Example</footer>
</body>
</html>
"""


def test_extract_markdown_removes_page_chrome_and_keeps_content():
    html = SAMPLE_DOCUSAURUS_HTML

    md = extract_markdown(html, url="https://docs.example.com/docs/sdk/getting-started")

    assert "# Getting Started" in md
    assert "Install the CLI and run your first **project**." in md
    assert "```bash\nuv add crwl2md\nuv run crwl2md --help\n```" in md
    assert "| Option | Default |" in md
    assert "Breadcrumbs" not in md
    assert "Edit this page" not in md
    assert "Previous Introduction" not in md
    assert "External Blog" not in md
    assert "\u200b" not in md
    assert "Copyright 2026" not in md


def test_extract_markdown_falls_back_to_article_without_main_landmark():
    html = """
    <html><head><title>Guide | Docs</title></head>
    <body>
      <header><nav><a href="/">Top</a></nav></header>
      <article>
        <h1>Guide</h1>
        <p>This guide explains how to crawl technical documentation.</p>
      </article>
      <aside><h2>Related Posts</h2></aside>
    </body></html>
    """

    md = extract_markdown(html, url="https://docs.example.com/guide")

    assert md == "# Guide\n\nThis guide explains how to crawl technical documentation."


def test_extract_markdown_supports_nested_code_lang_admonition_and_multiline_links():
    html = """
    <html><body><main>
      <h1>Install</h1>
      <div class="container_prVO language-bash">
        <div class="title_SCW8">Terminal</div>
        <div class="codeContainer_vNK6">
          <pre><code>npm install -g @elgato/cli</code></pre>
        </div>
      </div>
      <div class="theme-admonition theme-admonition-info alert alert--info">
        <div class="admonitionHeading_Gvgb"><span></span>info</div>
        <div class="admonitionContent_BuS1">
          <p>Read <a href="https://example.com/win">Install Node.js on\nWindows</a> for details.</p>
        </div>
      </div>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "```bash\nnpm install -g @elgato/cli\n```" in md
    assert "> **info**" in md
    assert "> Read [Install Node.js on Windows](https://example.com/win) for details." in md


def test_extract_markdown_empty_input():
    md = extract_markdown("   ")

    assert md == ""


def test_extract_page_metadata_prefers_h1_and_meta_description():
    md = "# Getting Started\n\nFallback paragraph text."

    meta = extract_page_metadata(SAMPLE_DOCUSAURUS_HTML, md)

    assert meta.title == "Getting Started"
    assert meta.description == "Learn how to install and configure Example SDK in minutes."


def test_extract_page_metadata_falls_back_to_first_paragraph():
    html = "<html><head><title>API Reference | MySite</title></head><body></body></html>"
    md = "\n".join(
        [
            "```python",
            "print('ignore code')",
            "```",
            "",
            "- list item",
            "",
            "This is the [first](https://example.com) paragraph with **bold** text.",
        ]
    )

    meta = extract_page_metadata(html, md)

    assert meta.title == "API Reference"
    assert meta.description == "This is the first paragraph with bold text."


def test_extract_sidebar_links_extracts_ordered_same_host_links():
    base_url = "https://docs.example.com/docs/sdk/getting-started"

    links = extract_sidebar_links(SAMPLE_DOCUSAURUS_HTML, base_url)

    assert links == [
        "https://docs.example.com/docs/intro",
        "https://docs.example.com/docs/sdk/getting-started",
        "https://docs.example.com/docs/sdk/actions",
    ]


def test_extract_sidebar_links_includes_active_leaf_item_rendered_without_anchor():
    html = """
    <html><body>
      <aside id="side-panel"><nav>
        <ul>
          <li>
            <span class="nav-item--active nav-section-no-index">Advanced</span>
            <ul>
              <li><span class="nav-item--active">Overview</span></li>
              <li><a href="../adaptive-strategies/">Adaptive Strategies</a></li>
              <li><a href="../virtual-scroll/">Virtual Scroll</a></li>
            </ul>
          </li>
        </ul>
      </nav></aside>
    </body></html>
    """

    links = extract_sidebar_links(html, "https://docs.crawl4ai.com/advanced/advanced-features/")

    assert links == [
        "https://docs.crawl4ai.com/advanced/advanced-features/",
        "https://docs.crawl4ai.com/advanced/adaptive-strategies/",
        "https://docs.crawl4ai.com/advanced/virtual-scroll/",
    ]


def test_extract_sidebar_links_supports_aria_current_and_ignores_non_link_controls():
    html = """
    <html><body>
      <aside class="toolbar"><nav>
        <ul><li class="is-active"><button class="active">Dark</button></li></ul>
      </nav></aside>
      <aside class="docs-sidebar"><nav>
        <ul>
          <li><button class="toggle--active">v2</button></li>
          <li><a href="/docs/intro">Intro</a></li>
          <li aria-current="page">Current</li>
          <li><a href="/docs/api">API</a></li>
        </ul>
      </nav></aside>
    </body></html>
    """

    links = extract_sidebar_links(html, "https://example.com/docs/current")

    assert links == [
        "https://example.com/docs/intro",
        "https://example.com/docs/current",
        "https://example.com/docs/api",
    ]


def test_extract_sidebar_links_prefers_real_anchor_over_earlier_active_badge():
    html = """
    <html><body>
      <aside><nav>
        <ul>
          <li class="current-version"><span>v1.0</span></li>
          <li><a href="/docs/intro">Intro</a></li>
          <li><a href="/docs/current">Current</a></li>
        </ul>
      </nav></aside>
    </body></html>
    """

    links = extract_sidebar_links(html, "https://example.com/docs/current")

    assert links == [
        "https://example.com/docs/intro",
        "https://example.com/docs/current",
    ]


def test_extract_sidebar_links_compares_differently_spelled_urls_as_the_same_page():
    html = """
    <html><body>
      <aside><nav>
        <ul>
          <li class="current-version"><span>v1.0</span></li>
          <li><a href="/ガイド/はじめに">はじめに</a></li>
          <li><a href="https://日本語.jp/ガイド/設定">設定</a></li>
          <li><a href="https://日本語.jp:8443/ガイド/他">他</a></li>
        </ul>
      </nav></aside>
    </body></html>
    """
    # Chromium reports the page URL with a Punycode host, an explicit default port here, and percent-encoding.
    base_url = "https://xn--wgv71a119e.jp:443/%E3%82%AC%E3%82%A4%E3%83%89/%E3%81%AF%E3%81%98%E3%82%81%E3%81%AB"

    links = extract_sidebar_links(html, base_url)

    assert links == [
        "https://xn--wgv71a119e.jp:443/ガイド/はじめに",
        "https://日本語.jp/ガイド/設定",
    ]


def test_extract_sidebar_links_keeps_relative_links_distinct_without_base_url():
    html = '<aside><nav><a href="./a">A</a><a href="./b">B</a><a href="../c">C</a></nav></aside>'

    links = extract_sidebar_links(html, "")

    assert links == ["./a", "./b", "../c"]


def test_extract_markdown_preserves_images_as_html_img_tags():
    html = """
    <html><body><main>
      <h1>Guide <img src="/img/badge.svg" alt=""></h1>
      <p><img data-src="../../assets/diagram.png" alt="Diagram" title="Architecture" width="640" height="360"></p>
      <p>Icon without alt text: <img src="icons/warn.png"></p>
      <table>
        <thead><tr><th>Preview</th></tr></thead>
        <tbody><tr><td><img src="/img/cell.png" alt="Cell preview" /></td></tr></tbody>
      </table>
    </main></body></html>
    """

    md = extract_markdown(html, url="https://docs.example.com/v1/guide/start/")

    assert '# Guide <img src="https://docs.example.com/img/badge.svg" alt="">' in md
    assert (
        '<img src="https://docs.example.com/v1/assets/diagram.png" alt="Diagram" title="Architecture" width="640" height="360">'
        in md
    )
    assert '<img src="https://docs.example.com/v1/guide/start/icons/warn.png">' in md
    assert '| <img src="https://docs.example.com/img/cell.png" alt="Cell preview"> |' in md


def test_extract_markdown_takes_the_first_srcset_url_per_the_srcset_grammar():
    html = """
    <html><body><main>
      <h1>Images</h1>
      <p><img srcset="https://res.cloudinary.com/demo/w_100,h_100/a.jpg 1x, https://res.cloudinary.com/demo/w_200,h_200/a.jpg 2x" alt="Cloudinary"></p>
      <p><img srcset=", leading.png 2x" alt="Leading comma"></p>
      <p><img src="kept.png" srcset=" , " alt="Empty srcset"></p>
      <p><img srcset="plain.png, other.png" alt="No descriptor"></p>
    </main></body></html>
    """

    md = extract_markdown(html, url="https://docs.example.com/guide/")

    assert '<img src="https://res.cloudinary.com/demo/w_100,h_100/a.jpg" alt="Cloudinary">' in md
    assert '<img src="https://docs.example.com/guide/leading.png" alt="Leading comma">' in md
    assert '<img src="https://docs.example.com/guide/kept.png" alt="Empty srcset">' in md
    assert '<img src="https://docs.example.com/guide/plain.png" alt="No descriptor">' in md


def test_extract_markdown_keeps_escaped_tag_names_in_prose_literal():
    html = """
    <html><head><title>Docs</title></head><body><main>
      <h1>The &lt;script&gt; element</h1>
      <p>Wrap it in &lt;div class="x"&gt; when 1 &lt; 2, and write <code>&lt;br&gt;</code> in code.</p>
      <p><img src="real.png" alt="Real"> and the text &lt;img src="fake.png"&gt; or \\&lt;b&gt;.</p>
    </main></body></html>
    """

    md = extract_markdown(html, url="https://docs.example.com/guide/")
    meta = extract_page_metadata(html, md)

    assert md.startswith(r"# The \<script> element" + "\n")
    assert r'Wrap it in \<div class="x"> when 1 < 2, and write `<br>` in code.' in md
    # A backslash already in the text is escaped too; otherwise `\\<b>` would let `<b>` through as raw HTML.
    assert (
        r'<img src="https://docs.example.com/guide/real.png" alt="Real"> and the text \<img src="fake.png"> or \\\<b>.'
        in md
    )
    assert meta.title == "The <script> element"


def test_extract_page_metadata_strips_sub_and_sup_tags_but_not_escaped_tag_names():
    html = "<html><body><main><p>H<sub>2</sub>O uses &lt;sub&gt; and \\&lt;sup&gt;.</p></main></body></html>"
    md = extract_markdown(html)

    meta = extract_page_metadata(html, md)

    assert meta.description == r"H2O uses <sub> and \<sup>."


def test_extract_markdown_handles_mdn_patterns():
    html = """
    <html><body>
      <main id="content" class="layout__content">
        <div class="translation-banner notecard note"><p>Translated notice</p></div>
        <h1>Regular expressions</h1>
        <aside class="layout__right-sidebar"><nav><h2>On this page</h2></nav></aside>
        <section>
          <h2 id="syntax" class="heading"><a class="heading-anchor" href="#syntax">Syntax</a></h2>
          <p>See <a href="/en-US/docs/Guide">the guide</a> for details.</p>
          <div class="notecard note"><p><strong>Note:</strong> Regular expressions use patterns.</p></div>
          <div class="code-example">
            <div class="example-header"><span class="language-name">js</span></div>
            <pre class="brush: js notranslate"><code>const re = /ab+c/g;</code></pre>
          </div>
        </section>
        <section class="content-section article-footer"><h2>Help improve MDN</h2></section>
      </main>
    </body></html>
    """

    md = extract_markdown(html, url="https://developer.mozilla.org/en-US/docs/RegExp")

    assert "Translated notice" not in md
    assert "On this page" not in md
    assert "Help improve MDN" not in md
    assert "## Syntax" in md
    assert "## [Syntax]" not in md
    assert "> **Note:** Regular expressions use patterns." in md
    assert "```js\nconst re = /ab+c/g;\n```" in md
    assert "\njs\n\n```js" not in md


def test_extract_markdown_handles_vitepress_and_zensical_containers():
    vitepress_html = """
    <html><body><main>
      <div class="vp-doc">
        <h1>CLI <a class="header-anchor" href="#cli">\u200b</a></h1>
        <div class="custom-block tip">
          <p class="custom-block-title">TIP</p>
          <p>Run vitepress dev.</p>
        </div>
        <div class="language-sh">
          <button class="copy"></button>
          <span class="lang">sh</span>
          <pre class="shiki"><code>vitepress dev</code></pre>
        </div>
      </div>
      <footer class="VPDocFooter"><a class="edit-link">Edit this page</a></footer>
    </main></body></html>
    """
    zensical_html = """
    <html><body><main class="md-main">
      <div class="md-sidebar md-sidebar--primary"><a href="/other">Other</a></div>
      <div class="md-content">
        <nav class="md-path"><a href="/">Home</a></nav>
        <article class="md-content__inner">
          <a href="https://github.com/org/repo/edit/main/doc.md" class="md-content__button">Edit this page</a>
          <h1>Create site<a class="headerlink" href="#create-site" title="Permanent link">¶</a></h1>
          <p>Bootstrap your docs.</p>
        </article>
      </div>
    </main></body></html>
    """

    vp_md = extract_markdown(vitepress_html)
    zen_md = extract_markdown(zensical_html)

    assert vp_md.startswith("# CLI\n")
    assert "> **TIP**\n>\n> Run vitepress dev." in vp_md
    assert "```sh\nvitepress dev\n```" in vp_md
    assert "\nsh\n\n```sh" not in vp_md
    assert "Edit this page" not in vp_md

    assert zen_md == "# Create site\n\nBootstrap your docs."


def test_extract_page_metadata_preserves_snake_case_and_ignores_img_tags():
    html = "<html><head><title>Config | Docs</title></head><body></body></html>"
    md = "\n".join(
        [
            '<img src="https://example.com/banner.png" alt="Banner">',
            "",
            'Use `max_depth` <img src="https://example.com/icon.png" alt=""> to configure crawling.',
        ]
    )

    meta = extract_page_metadata(html, md)

    assert meta.title == "Config"
    assert meta.description == "Use max_depth to configure crawling."


def test_extract_markdown_keeps_empty_link_like_code_intact():
    html = """
    <html><body><main>
      <h1>Sort</h1>
      <pre><code class="language-cpp">std::sort(v.begin(), v.end(), [](int a, int b) { return a &lt; b; });</code></pre>
      <p>Pass a lambda such as <code>[](int x)</code>.</p>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "std::sort(v.begin(), v.end(), [](int a, int b) { return a < b; });" in md
    assert "`[](int x)`" in md


def test_extract_markdown_drops_icon_only_links():
    html = """
    <html><body><main>
      <h1>Title</h1>
      <p>See the source <a href="https://github.com/org/repo"><svg><path d="M0 0"/></svg></a> or
      <a href="/logo"><img src="/logo.png" alt="Logo"></a>.</p>
    </main></body></html>
    """

    md = extract_markdown(html, url="https://docs.example.com/")

    assert "github.com" not in md
    assert '[<img src="https://docs.example.com/logo.png" alt="Logo">](/logo)' in md


def test_extract_markdown_preserves_blank_lines_and_indentation_inside_code_blocks():
    html = (
        "<html><body><main><h1>Code</h1>"
        '<pre><code class="language-python">def a():\n    pass\n\n\ndef b():\n    pass</code></pre>'
        "</main></body></html>"
    )

    md = extract_markdown(html)

    assert "```python\ndef a():\n    pass\n\n\ndef b():\n    pass\n```" in md


def test_extract_markdown_collapses_blank_lines_in_prose():
    html = "<html><body><main><h1>Title</h1><div><div><p>One</p></div></div><div><p>Two</p></div></main></body></html>"

    md = extract_markdown(html)

    assert md == "# Title\n\nOne\n\nTwo"


def test_extract_markdown_collapses_spaces_left_by_removed_inline_elements():
    html = (
        '<html><body><main><p>Press <span class="material-icons">settings</span> then save.</p>'
        "<p>Run <button>Copy</button> it.</p></main></body></html>"
    )

    md = extract_markdown(html)

    assert md == "Press then save.\n\nRun it."


def test_extract_markdown_keeps_line_breaks_as_backslash_breaks():
    html = "<html><body><main><h1>Address</h1><p>Line one<br>Line two</p></main></body></html>"

    md = extract_markdown(html)

    assert "Line one\\\nLine two" in md


def test_extract_markdown_drops_line_breaks_that_do_not_separate_inline_content():
    html = """
    <html><body><main>
      <p>Intro</p>
      <p><br></p>
      <p><br>Leading break</p>
      <p>Trailing break<br></p>
      <p><strong>Bold<br></strong>after</p>
      <p><a href="/x"><br>Link</a> tail</p>
      <p><!-- comment --><br>After comment</p>
      <p><em>Inside<br>emphasis</em></p>
      <p>Blank<br><br>line</p>
      <div><p>Above</p><br><p>Below</p></div>
      <ul><li>Item<br><ul><li>Child</li></ul></li></ul>
      <pre><code>keep<br>code</code></pre>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert md == (
        "Intro\n\nLeading break\n\nTrailing break\n\n**Bold**\\\nafter\n\n[Link](/x) tail\n\nAfter comment"
        "\n\n*Inside\\\nemphasis*\n\nBlank\\\n\\\nline\n\nAbove\n\nBelow\n\n- Item\n  - Child\n\n```\nkeep\ncode\n```"
    )


def test_extract_markdown_judges_line_breaks_by_what_the_neighbors_output():
    html = """
    <html><body><main>
      <div>Before address<br><address>Address line</address></div>
      <div>Before figure<br><figure><img src="https://example.com/a.png" alt="A"><figcaption>Caption</figcaption></figure></div>
      <p>Before iframe<br><iframe src="https://example.com/embed"></iframe></p>
      <p>Before space<br>&nbsp;&#x3000;</p>
      <p>Before math<br><span class="katex-display"><span class="katex"><math><semantics><mi>x</mi><annotation encoding="application/x-tex">x^2</annotation></semantics></math></span></span></p>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert md == (
        "Before address\\\nAddress line\n\n"
        'Before figure\\\n<img src="https://example.com/a.png" alt="A">\n\nCaption\n\n'
        "Before iframe\n\nBefore space\n\nBefore math\n\n$$\nx^2\n$$"
    )


def test_extract_markdown_converts_typed_backticks_to_inline_code_only_when_they_pair_up():
    html = """
    <html><body><main>
      <p>Wrap `**` or `__` and `&lt;div&gt;` in backticks, but escape *this* and a_b.</p>
      <p>Spans <b>between</b> `a*` and ` b_ ` stay paired, and ```plain``` stays as typed.</p>
      <p>Only `plain` spans `here`.</p>
      <p>Press the ` key (<b>backtick</b>), then type `&lt;script&gt;` to start.</p>
      <p>Write \\`*not code*` here.</p>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert md == (
        "Wrap `**` or `__` and `<div>` in backticks, but escape \\*this\\* and a\\_b.\n\n"
        "Spans **between** `a*` and `b_` stay paired, and ```plain``` stays as typed.\n\n"
        "Only `plain` spans `here`.\n\n"
        "Press the ` key (**backtick**), then type `\\<script>` to start.\n\n"
        "Write \\`\\*not code\\*` here."
    )


def test_extract_page_metadata_keeps_inline_code_text_in_title_and_description():
    html = """
    <html><body><main>
      <h1>`**` と `__` の違い</h1>
      <p>Call <code>__init__</code> or `*args` first.</p>
    </main></body></html>
    """
    md = extract_markdown(html)

    meta = extract_page_metadata(html, md)

    assert meta.title == "** と __ の違い"
    assert meta.description == "Call __init__ or *args first."


def test_extract_markdown_unwraps_images_linking_to_themselves():
    html = """
    <html><body><main>
      <p><a href="https://cdn.example.com/a.png" data-lightbox=""><img src="https://cdn.example.com/a.png" alt="Same"></a></p>
      <p><a href="/img/b.png"><img src="https://example.com/img/b.png" alt="Relative"></a></p>
      <p><a href="/img/c-large.png"><img src="/img/c-small.png" alt="Thumbnail"></a></p>
      <p><a href="/img/d.png"><img src="/img/d.png" alt="Captioned"> Caption</a></p>
      <p><a href="/img/e.png" title="Open full size"><img src="/img/e.png" alt="Titled"></a></p>
    </main></body></html>
    """

    md = extract_markdown(html, url="https://example.com/docs/page")

    assert md == (
        '<img src="https://cdn.example.com/a.png" alt="Same">\n\n'
        '<img src="https://example.com/img/b.png" alt="Relative">\n\n'
        '[<img src="https://example.com/img/c-small.png" alt="Thumbnail">](/img/c-large.png)\n\n'
        '[<img src="https://example.com/img/d.png" alt="Captioned"> Caption](/img/d.png)\n\n'
        '[<img src="https://example.com/img/e.png" alt="Titled">](/img/e.png "Open full size")'
    )


def test_extract_markdown_drops_blank_line_between_list_item_paragraph_and_nested_list():
    html = """
    <html><body><main>
      <ul>
        <li><p>Parent</p><ul><li><p>Child</p></li></ul></li>
        <li><p>Sibling</p></li>
      </ul>
      <p>Ordered:</p>
      <ol><li><p>First</p><ol><li><p>Nested</p></li></ol></li></ol>
      <p>Emptied paragraph:</p>
      <ul><li><p>Item</p><p><br></p><ul><li>Sub</li></ul></li></ul>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert md == (
        "- Parent\n  - Child\n- Sibling\n\nOrdered:\n\n1. First\n   1. Nested\n\nEmptied paragraph:\n\n- Item\n  - Sub"
    )


def test_extract_markdown_separates_list_item_image_line_from_nested_list():
    html = """
    <html><body><main>
      <ol><li><a href="https://example.com/a.png"><img src="https://example.com/a.png" alt="A"></a><ul><li>Linked</li></ul></li></ol>
      <ul><li><p><img src="https://example.com/b.png" alt="B"></p><ul><li>Paragraph</li></ul></li></ul>
      <p>Break:</p>
      <ul><li><img src="https://example.com/c.png" alt="C"><br><ul><li>Break</li></ul></li></ul>
      <p>Text after image:</p>
      <ul><li><img src="https://example.com/d.png" alt="D"> caption<ul><li>Child</li></ul></li></ul>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert md == (
        '1. <img src="https://example.com/a.png" alt="A">\n\n   - Linked\n\n'
        '- <img src="https://example.com/b.png" alt="B">\n\n  - Paragraph\n\n'
        'Break:\n\n- <img src="https://example.com/c.png" alt="C">\n\n  - Break\n\n'
        'Text after image:\n\n- <img src="https://example.com/d.png" alt="D"> caption\n  - Child'
    )


def test_extract_markdown_keeps_blank_line_where_nested_list_cannot_follow_paragraph_text():
    html = """
    <html><body><main>
      <ul><li><p>Steps continued</p><ol start="3"><li>Third</li><li>Fourth</li></ol></li></ul>
      <p>Two paragraphs:</p>
      <ul><li><p>First paragraph</p><p>Second paragraph</p><ul><li>Child</li></ul></li></ul>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert md == (
        "- Steps continued\n\n  3. Third\n  4. Fourth\n\n"
        "Two paragraphs:\n\n- First paragraph\n\n  Second paragraph\n\n  - Child"
    )


def test_extract_markdown_joins_code_lines_wrapped_in_block_elements():
    docusaurus_html = """
    <html><body><main><h1>Run</h1>
      <pre class="prism-code language-bash"><code><div class="token-line"><span>cd my-website</span><br></div><div class="token-line"><span>npm run start</span><br></div></code></pre>
    </main></body></html>
    """
    expressive_code_html = """
    <html><body><main><h1>Run</h1>
      <pre data-language="js"><code><div class="ec-line"><div class="code"><span>const a = 1;</span></div></div><div class="ec-line"><div class="code"><span>const b = 2;</span></div></div></code></pre>
    </main></body></html>
    """

    docusaurus_md = extract_markdown(docusaurus_html)
    expressive_code_md = extract_markdown(expressive_code_html)

    assert "```bash\ncd my-website\nnpm run start\n```" in docusaurus_md
    assert "```js\nconst a = 1;\nconst b = 2;\n```" in expressive_code_md


def test_extract_markdown_lengthens_fence_for_code_containing_backtick_fences():
    html = (
        "<html><body><main><h1>Docs</h1>"
        '<pre><code class="language-markdown">```python\nprint(1)\n```</code></pre>'
        "<p>After.</p></main></body></html>"
    )

    md = extract_markdown(html)

    assert "````markdown\n```python\nprint(1)\n```\n````" in md
    assert md.endswith("After.")


def test_extract_markdown_keeps_labeled_tab_panels_but_drops_hidden_nodes():
    html = """
    <html><body><main>
      <h1>Install</h1>
      <div class="tabs-container">
        <ul role="tablist"><li role="tab" aria-selected="true">npm</li><li role="tab">Yarn</li></ul>
        <div>
          <div role="tabpanel"><pre><code class="language-bash">npm install foo</code></pre></div>
          <div role="tabpanel" hidden=""><pre><code class="language-bash">yarn add foo</code></pre></div>
        </div>
      </div>
      <p hidden>Hidden note</p>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "**npm**\n\n```bash\nnpm install foo\n```" in md
    assert "**Yarn**\n\n```bash\nyarn add foo\n```" in md
    assert "- npm" not in md
    assert "Hidden note" not in md


def test_extract_markdown_keeps_content_hidden_until_found():
    html = """
    <html><body><main>
      <h1>FAQ</h1>
      <div hidden="until-found"><p>Collapsed answer.</p></div>
      <div hidden="UNTIL-FOUND"><p>Upper-case answer.</p></div>
      <p hidden>Hidden note</p>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert md == "# FAQ\n\nCollapsed answer.\n\nUpper-case answer."


def test_extract_markdown_converts_starlight_asides_to_blockquotes():
    html = """
    <html><body><main>
      <h1>Guide</h1>
      <aside aria-label="Caution" class="starlight-aside starlight-aside--caution">
        <p class="starlight-aside__title" aria-hidden="true"><svg><path d="M0 0"/></svg>Caution</p>
        <div class="starlight-aside__content"><p>Do not delete the lock file.</p></div>
      </aside>
      <aside class="right-sidebar"><p>On this page</p></aside>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "> **Caution**\n>\n> Do not delete the lock file." in md
    assert "On this page" not in md


def test_extract_markdown_converts_nested_admonitions_to_nested_blockquotes():
    html = """
    <html><body><main>
      <h1>Guide</h1>
      <aside class="starlight-aside starlight-aside--note">
        <div class="starlight-aside__content"><p>Outer note.</p>
          <aside class="starlight-aside starlight-aside--caution">
            <p class="starlight-aside__title">Caution</p>
            <div class="starlight-aside__content"><p>Inner caution.</p></div>
          </aside>
        </div>
      </aside>
      <blockquote><p>Quoted.</p>
        <div class="admonition note"><p class="admonition-title">Note</p><p>Inside a quote.</p></div>
      </blockquote>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "> Outer note.\n>\n> > **Caution**\n> >\n> > Inner caution." in md
    assert "> Quoted.\n>\n> > **Note**\n> >\n> > Inside a quote." in md


def test_extract_markdown_keeps_titles_of_outer_asides_and_of_asides_inside_blockquotes():
    html = """
    <html><body><main>
      <h1>Guide</h1>
      <aside class="starlight-aside starlight-aside--tip">
        <p class="starlight-aside__title">Tip</p>
        <div class="starlight-aside__content"><p>Outer tip.</p>
          <aside class="starlight-aside starlight-aside--danger">
            <p class="starlight-aside__title">Danger</p>
            <div class="starlight-aside__content"><p>Inner danger.</p></div>
          </aside>
        </div>
      </aside>
      <blockquote><p>Quoted.</p>
        <aside class="starlight-aside starlight-aside--note">
          <p class="starlight-aside__title">Note</p>
          <div class="starlight-aside__content"><p>Aside in a quote.</p></div>
        </aside>
      </blockquote>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "> **Tip**\n>\n> Outer tip.\n>\n> > **Danger**\n> >\n> > Inner danger." in md
    assert "> Quoted.\n>\n> > **Note**\n> >\n> > Aside in a quote." in md


def test_extract_markdown_keeps_section_headers_and_drops_navigation_headers():
    html = """
    <html><body><main>
      <header><nav><a href="/">Home</a></nav><h2>Site menu</h2></header>
      <h1>Doc</h1>
      <section><header><h2>Section title</h2><p>Lead text.</p></header><p>Body text.</p></section>
      <header><p>Updated yesterday</p></header>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "## Section title\n\nLead text.\n\nBody text." in md
    assert "Site menu" not in md
    assert "Updated yesterday" not in md


def test_extract_markdown_detects_sphinx_code_language():
    html = """
    <html><body><div role="main">
      <h1>API</h1>
      <div class="highlight-python notranslate"><div class="highlight"><pre><span></span>import os</pre></div></div>
      <div class="highlight-default notranslate"><div class="highlight"><pre>plain output</pre></div></div>
    </div></body></html>
    """

    md = extract_markdown(html)

    assert "```python\nimport os\n```" in md
    assert "```\nplain output\n```" in md


def test_extract_markdown_ignores_non_language_names_and_hljs_auto_detected_classes():
    html = """
    <html><body><main>
      <h1>Snippets</h1>
      <div class="highlight"><pre><code data-highlighted="yes" class="hljs language-graphql">cfg = BrowserConfig()</code></pre></div>
      <div class="highlight"><pre><code data-highlighted="yes" class="hljs language-undefined">crwl profiles</code></pre></div>
      <pre data-language="plaintext"><code class="language-text">plain output</code></pre>
      <pre><code data-highlighted="yes" class="language-python hljs">import asyncio</code></pre>
      <pre><code data-highlighted="yes" class="py hljs language-python">import os</code></pre>
      <pre class="language-bash"><code data-highlighted="yes" class="hljs language-bash">echo ok</code></pre>
      <pre><code class="hljs language-rust">fn main() {}</code></pre>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "```\ncfg = BrowserConfig()\n```" in md
    assert "```\ncrwl profiles\n```" in md
    assert "```\nplain output\n```" in md
    assert "```python\nimport asyncio\n```" in md
    assert "```python\nimport os\n```" in md
    assert "```bash\necho ok\n```" in md
    assert "```rust\nfn main() {}\n```" in md


def test_extract_markdown_ignores_locale_class_on_code_block_ancestors():
    html = '<html><body><main class="lang-ja"><h1>X</h1><pre><code>plain text</code></pre></main></body></html>'

    md = extract_markdown(html)

    assert "```\nplain text\n```" in md


def test_extract_markdown_ignores_language_classes_outside_the_main_container():
    html = '<html><body><div class="highlight-python"><main><pre>plain text</pre></main></div></body></html>'

    md = extract_markdown(html)

    assert md == "```\nplain text\n```"


def test_extract_markdown_prefers_real_image_url_over_lazy_loading_placeholder():
    html = """
    <html><body><main>
      <h1>Images</h1>
      <p><img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" data-src="/img/real.png" alt="Lazy"></p>
      <p><img srcset="/img/small.png 1x, /img/large.png 2x" alt="Responsive"></p>
      <p><img src="data:image/png;base64,iVBORw0KGgo=" alt="Inline"></p>
    </main></body></html>
    """

    md = extract_markdown(html, url="https://docs.example.com/guide")

    assert '<img src="https://docs.example.com/img/real.png" alt="Lazy">' in md
    assert '<img src="https://docs.example.com/img/small.png" alt="Responsive">' in md
    assert '<img src="data:image/png;base64,iVBORw0KGgo=" alt="Inline">' in md


def test_extract_page_metadata_strips_markup_from_title():
    md = '# Guide <img src="https://example.com/badge.svg" alt=""> `foo()` [link](/x) for snake\\_case\n\nBody.'

    meta = extract_page_metadata("", md)

    assert meta.title == "Guide foo() link for snake_case"


def test_extract_page_metadata_uses_first_paragraph_starting_with_emphasis_or_dash():
    bold_md = "# T\n\n- list item\n\n**Important:** read this first.\n\nSecond paragraph."
    dash_md = "# T\n\n---\n\n--verbose enables logging.\n\nSecond paragraph."

    bold_meta = extract_page_metadata("", bold_md)
    dash_meta = extract_page_metadata("", dash_md)

    assert bold_meta.description == "Important: read this first."
    assert dash_meta.description == "--verbose enables logging."


def test_extract_markdown_keeps_standard_link_syntax_when_text_matches_href():
    html = (
        "<html><body><main>"
        '<p>See <a href="guide.html">guide.html</a>, '
        '<a href="/docs/api">/docs/api</a>, and '
        '<a href="https://example.org/x">https://example.org/x</a>.</p>'
        "</main></body></html>"
    )

    md = extract_markdown(html, url="https://example.org/docs/intro")

    assert "[guide.html](guide.html)" in md
    assert "[/docs/api](/docs/api)" in md
    assert "[https://example.org/x](https://example.org/x)" in md


def test_extract_markdown_and_sidebar_honor_base_href():
    html = """
    <html>
      <head>
        <base target="_blank">
        <base href="https://cdn.example.com/v2/">
        <base href="https://ignored.example.com/">
      </head>
      <body>
        <aside><nav><a href="guide">Guide</a></nav></aside>
        <main><p><img src="img/a.png" alt="A"></p></main>
      </body>
    </html>
    """

    md = extract_markdown(html, url="https://example.com/docs/intro")
    sidebar = extract_sidebar_links(html, "https://cdn.example.com/docs/intro")

    assert '<img src="https://cdn.example.com/v2/img/a.png" alt="A">' in md
    assert sidebar == ["https://cdn.example.com/v2/guide"]


def test_extract_markdown_honors_relative_base_href():
    html = '<html><head><base href="/v2/"></head><body><main><p><img src="img/a.png" alt="A"></p></main></body></html>'

    md = extract_markdown(html, url="https://example.com/docs/intro")

    assert '<img src="https://example.com/v2/img/a.png" alt="A">' in md


def test_extract_markdown_escapes_pipes_and_preserves_pre_lines_in_tables():
    html = """
    <html><body><main>
      <table>
        <thead><tr><th>Type|Kind</th><th>Example</th></tr></thead>
        <tbody>
          <tr><td>a|b</td><td><code>x|y</code></td></tr>
          <tr><td>multi</td><td><pre>line1\nline2</pre></td></tr>
        </tbody>
      </table>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert r"| Type\|Kind | Example |" in md
    assert r"| a\|b | `x\|y` |" in md
    assert "| multi | `line1`<br>`line2` |" in md


def test_extract_markdown_preserves_sub_and_sup_tags_while_metadata_strips_them():
    html = "<html><body><main><h1>H<sub>2</sub>O</h1><p>Compute x<sup>2</sup>.</p></main></body></html>"

    md = extract_markdown(html)
    meta = extract_page_metadata(html, md)

    assert md == "# H<sub>2</sub>O\n\nCompute x<sup>2</sup>."
    assert meta.title == "H2O"
    assert meta.description == "Compute x2."


def test_extract_markdown_keeps_all_articles_when_multiple_exist_without_main():
    html = """
    <html><body>
      <header><nav><a href="/">Home</a></nav></header>
      <article><h2>First</h2><p>First body.</p></article>
      <article><h2>Second</h2><p>Second body.</p></article>
      <footer>Footer</footer>
    </body></html>
    """

    md = extract_markdown(html)

    assert "## First\n\nFirst body." in md
    assert "## Second\n\nSecond body." in md
    assert "Footer" not in md


def test_extract_markdown_selects_the_top_level_article_containing_nested_articles():
    html = """
    <html><body>
      <header><p>Site header</p></header>
      <article><h1>Post</h1><p>Post body.</p><article><p>Reply body.</p></article></article>
      <footer>Footer</footer>
    </body></html>
    """

    md = extract_markdown(html)

    assert md == "# Post\n\nPost body.\n\nReply body."


def test_extract_page_metadata_ignores_site_name_heading_outside_main_content():
    html = """
    <html><head><title>Real Page Title | Site</title></head><body>
      <header><h1>Site Name</h1></header>
      <main><h2>Section</h2><p>Body text.</p></main>
    </body></html>
    """
    md = extract_markdown(html)

    meta = extract_page_metadata(html, md)

    assert meta.title == "Real Page Title"


def test_extract_markdown_drops_closed_dialogs_and_tooltips():
    html = """
    <html><body><main>
      <h1>Article</h1>
      <p role="tooltip">Share on X</p>
      <dialog aria-modal="true"><p>Are you sure you want to delete?</p></dialog>
      <dialog open><p>Active notice</p></dialog>
      <p>Body paragraph.</p>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "Share on X" not in md
    assert "delete" not in md
    assert "Active notice" in md
    assert "Body paragraph." in md


def test_extract_markdown_collapses_block_children_inside_anchor_for_link_rewriting():
    html = """
    <html><body><main>
      <a href="/topics/zenn">
        <div><img src="/img/topic.png" alt="" width="24" height="24"></div>
        <div>Zenn</div>
      </a>
    </main></body></html>
    """

    md = extract_markdown(html, url="https://example.com/articles/demo")
    rewritten = rewrite_markdown_links(md, "https://example.com/articles/demo", "", {})

    assert "\n" not in md
    assert (
        rewritten
        == '[<img src="https://example.com/img/topic.png" alt="" width="24" height="24"> Zenn](https://example.com/topics/zenn)'
    )


def test_extract_markdown_converts_katex_and_embed_katex_to_latex():
    html = """
    <html><body><main>
      <h1>Math</h1>
      <section class="zenn-katex">
        <embed-katex display-mode="1" data-tex-source="\ne^{i\\theta} = \\cos\\theta + i\\sin\\theta\n">
          <span class="katex-display"><span class="katex">
            <span class="katex-mathml"><math display="block"><semantics><mrow>eiθ</mrow>
              <annotation encoding="application/x-tex">\ne^{i\\theta} = \\cos\\theta + i\\sin\\theta\n</annotation>
            </semantics></math></span>
            <span aria-hidden="true" class="katex-html">eiθ</span>
          </span></span>
        </embed-katex>
      </section>
      <p>Inline <embed-katex data-tex-source="a\\ne0"><span class="katex">
        <span class="katex-mathml"><math><semantics><mrow>a≠0</mrow>
          <annotation encoding="application/x-tex">a\\ne0</annotation>
        </semantics></math></span>
        <span aria-hidden="true" class="katex-html">a≠0</span>
      </span></embed-katex> and unhydrated <embed-katex data-tex-source="x_1 + x_2"></embed-katex> and SSR <embed-katex><eq class="zenn-katex">b_0</eq></embed-katex>.</p>
      <embed-katex display-mode="1">\ny = mx + c\n</embed-katex>
      <p>Standard <span class="katex"><span class="katex-mathml"><math><semantics>
        <annotation encoding="application/x-tex">\\alpha_0</annotation>
      </semantics></math></span><span aria-hidden="true" class="katex-html">α0</span></span>.</p>
      <span class="katex-display"><span class="katex"><span class="katex-mathml"><math display="block"><semantics>
        <annotation encoding="application/x-tex">\\sum_{i=1}^n i</annotation>
      </semantics></math></span><span aria-hidden="true" class="katex-html">Σ</span></span></span>
      <table>
        <thead><tr><th>Formula</th></tr></thead>
        <tbody><tr><td><span class="katex-display"><span class="katex"><span class="katex-mathml"><math display="block"><semantics>
          <annotation encoding="application/x-tex">a + b</annotation>
        </semantics></math></span></span></span></td></tr></tbody>
      </table>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "$$\ne^{i\\theta} = \\cos\\theta + i\\sin\\theta\n$$" in md
    assert "Inline $a\\ne0$ and unhydrated $x_1 + x_2$ and SSR $b_0$." in md
    assert "$$\ny = mx + c\n$$" in md
    assert "Standard $\\alpha_0$." in md
    assert "$$\n\\sum_{i=1}^n i\n$$" in md
    assert "| $a + b$ |" in md
    assert "eiθ" not in md
    assert "a≠0" not in md


def test_extract_markdown_preserves_gfm_task_list_checkboxes():
    html = """
    <html><body><main>
      <h1>Tasks</h1>
      <input type="checkbox" checked>
      <ul>
        <li class="task-list-item"><input type="checkbox" disabled>タスク1</li>
        <li class="task-list-item"><input type="checkbox" checked disabled> タスク2
          <ul>
            <li><p><input type="checkbox" checked> Subtask</p></li>
          </ul>
        </li>
      </ul>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "- [ ] タスク1" in md
    assert "- [x] タスク2" in md
    assert "  - [x] Subtask" in md


def test_extract_markdown_preserves_details_and_summary_elements():
    html = """
    <html><head><title>Accordion</title></head><body><main>
      <details>
        <summary>アンダースコア _ を含む &lt;tag&gt;</summary>
        <div class="details-content"><p>折りたたみの中身</p></div>
      </details>
      <details open>
        <summary>Code sample</summary>
        <pre><code class="language-rb">puts 'ok'</code></pre>
      </details>
      <details><p>No summary body</p></details>
      <p>Lead paragraph for metadata.</p>
    </main></body></html>
    """

    md = extract_markdown(html)
    meta = extract_page_metadata(html, md)

    assert "<details>\n<summary>アンダースコア _ を含む &lt;tag&gt;</summary>\n\n折りたたみの中身\n\n</details>" in md
    assert "<details open>\n<summary>Code sample</summary>\n\n```rb\nputs 'ok'\n```\n\n</details>" in md
    assert "<details>\n\nNo summary body\n\n</details>" in md
    assert meta.description == "折りたたみの中身"


def test_extract_markdown_handles_qiita_article_structure_notes_and_embeds():
    html = """
    <html><head><title>Qiita CLI Guide - Qiita</title></head><body>
      <main>
        <section class="left-actions">
          <p role="tooltip">Share on X</p>
          <dialog aria-modal="true"><p>Delete article</p></dialog>
        </section>
        <div class="p-items_main">
          <article>
            <div class="article-header">
              <h1>Qiita CLI Guide</h1>
              <ul><li><a href="/tags/qiita">Qiita</a></li></ul>
            </div>
            <section class="it-MdContent">
              <div id="personal-public-article-body">
                <h1>Commands</h1>
                <div class="note info"><span class="fa fa-check-circle"></span><div><p>Info message.</p></div></div>
                <div class="note warn"><span class="fa fa-exclamation-circle"></span><div><p>Warn message.</p></div></div>
                <div class="note alert"><span class="fa fa-times-circle"></span><div><p>Alert message.</p></div></div>
                <p><iframe src="https://qiita.com/embed-contents/link-card#id1" data-content="https%3A%2F%2Fqiita.com%2FQiita%2Fitems%2F12345"></iframe></p>
                <iframe src="https://qiita.com/embed-contents/mermaid#id2" data-content='{"data":"graph TD;\\n A-->B;","key":"k"}'></iframe>
              </div>
            </section>
            <div class="signup-cta"><p>Register as a new user</p></div>
          </article>
        </div>
      </main>
    </body></html>
    """

    md = extract_markdown(html, url="https://qiita.com/user/items/abc")
    meta = extract_page_metadata(html, md)
    meta_without_md = extract_page_metadata(html, "")

    assert md.startswith("# Qiita CLI Guide\n\n# Commands")
    assert meta.title == "Qiita CLI Guide"
    assert meta_without_md.title == "Qiita CLI Guide"
    assert "Share on X" not in md
    assert "Delete article" not in md
    assert "Register as a new user" not in md
    assert "> Info message." in md
    assert "> **Warning**\n>\n> Warn message." in md
    assert "> **Alert**\n>\n> Alert message." in md
    assert "[https://qiita.com/Qiita/items/12345](https://qiita.com/Qiita/items/12345)" in md
    assert "```mermaid\ngraph TD;\n A-->B;\n```" in md


def test_extract_markdown_handles_zenn_article_structure_messages_and_embeds():
    html = """
    <html><head><meta property="og:title" content="Zenn Markdown Guide"></head><body>
      <article class="article-container">
        <aside class="author-bar"><a href="/zenn">Zenn</a></aside>
        <header class="article-header">
          <div>👩‍💻</div>
          <h1><span>Zenn Markdown Guide</span></h1>
        </header>
        <section class="article-content">
          <div class="article-main">
            <div class="topics"><a href="/topics/zenn">Zenn</a></div>
            <div class="znc">
              <p>Lead paragraph explaining Markdown syntax.</p>
              <aside class="msg message"><span class="msg-symbol">!</span><div class="msg-content"><p>Normal note.</p></div></aside>
              <aside class="msg alert"><span class="msg-symbol">!</span><div class="msg-content"><p>Danger alert.</p></div></aside>
              <details>
                <summary>Nested</summary>
                <div class="details-content">
                  <aside class="msg message"><span class="msg-symbol">!</span><div class="msg-content"><p>Inside details.</p></div></aside>
                </div>
              </details>
              <p><span class="embed-block zenn-embedded zenn-embedded-card"><iframe data-content="https%3A%2F%2Fzenn.dev%2Fzenn%2Farticles%2Fdemo" src="https://embed.zenn.studio/card#1"></iframe></span><a href="https://zenn.dev/zenn/articles/demo" style="display: none">https://zenn.dev/zenn/articles/demo</a></p>
              <p><span class="embed-block zenn-embedded zenn-embedded-card"><iframe data-content="https%3A%2F%2Fexample.com%2Fcard-only" src="https://embed.zenn.studio/card#2"></iframe></span></p>
              <span class="embed-block zenn-embedded zenn-embedded-mermaid"><iframe data-content="graph%20LR%0A%20%20A%20--%3E%20B" src="https://embed.zenn.studio/mermaid#3"></iframe></span>
              <span class="embed-block zenn-embedded zenn-embedded-html"><iframe data-content="%3Cdiv%3EHi%3C%2Fdiv%3E" src="https://embed.zenn.studio/html#4"></iframe></span>
            </div>
          </div>
          <div id="discuss">
            <h3>Discussion</h3>
            <article><div class="znc"><p>User comment text</p></div></article>
          </div>
        </section>
        <div class="floating-actions">Like 100</div>
      </article>
    </body></html>
    """

    md = extract_markdown(html, url="https://zenn.dev/zenn/articles/markdown-guide")
    meta = extract_page_metadata(html, md)

    assert md.startswith("# Zenn Markdown Guide\n\nLead paragraph explaining Markdown syntax.")
    assert meta.title == "Zenn Markdown Guide"
    assert meta.description == "Lead paragraph explaining Markdown syntax."
    assert "> Normal note." in md
    assert "! Normal note." not in md
    assert "> **Alert**\n>\n> Danger alert." in md
    assert "<details>\n<summary>Nested</summary>\n\n> Inside details.\n\n</details>" in md
    assert md.count("https://zenn.dev/zenn/articles/demo") == 2
    assert "[https://example.com/card-only](https://example.com/card-only)" in md
    assert "```mermaid\ngraph LR\n  A --> B\n```" in md
    assert "```html\n<div>Hi</div>\n```" in md
    assert "User comment text" not in md
    assert "Like 100" not in md
    assert "👩‍💻" not in md


def test_extract_markdown_handles_note_article_structure_and_embeds():
    html = """
    <html><head><meta name="description" content="note の記事の説明"></head><body>
      <main id="main-content">
        <div>
          <article id="note-article">
            <div class="mb-8">
              <figure class="relative">
                <a href="https://assets.st-note.com/eyecatch.png" data-lightbox=""><img src="https://assets.st-note.com/eyecatch.png" alt="見出し画像"></a>
              </figure>
              <div class="mx-4">
                <div class="mb-5"><h1>noteの記事タイトル</h1></div>
                <div class="flex"><a href="https://note.com/creator">著者名</a><div>2026年1月2日 03:04</div></div>
              </div>
              <div class="relative">
                <div data-name="body" id="note-body" class="note-common-styles__textnote-body">
                  <p name="p1" id="p1">最初の段落です。</p>
                  <div role="presentation" data-table-of-contents=""><nav aria-label="目次"><details><summary>目次</summary><ol><li><a href="#h1">見出し</a></li></ol></details></nav></div>
                  <h2 name="h1" id="h1">見出し</h2>
                  <p name="p2" id="p2"><br></p>
                  <p name="p3" id="p3">`**` で太字にします。<br></p>
                  <figure name="f1" id="f1"><a href="https://assets.st-note.com/img/1.png?width=1200" data-lightbox=""><img src="https://assets.st-note.com/img/1.png?width=1200" alt="図1"></a><figcaption>図の説明</figcaption></figure>
                  <ul name="u1" id="u1"><li><p name="l1" id="l1">親</p><ul name="u2" id="u2"><li><p name="l2" id="l2">子</p></li></ul></li></ul>
                  <figure name="e1" id="e1" embedded-service="note" data-src="https://note.com/creator/n/n0123456789ab">
                    <div data-name="embedContainer"><div><iframe class="note-embed" data-src="https://note.com/embed/notes/n0123456789ab"></iframe><a href="https://note.com/creator/n/n0123456789ab"></a></div></div>
                  </figure>
                  <figure name="e2" id="e2" embedded-service="external-article" data-src="null">
                    <div data-name="embedContainer"><div><span><div class="external-article-widget">
                      <a href="https://example.com/card"><strong class="external-article-widget-title">カードのタイトル</strong><em class="external-article-widget-description">カードの説明文</em><em class="external-article-widget-url">example.com</em></a>
                      <a class="external-article-widget-image" href="https://example.com/card"></a>
                    </div></span></div></div>
                  </figure>
                  <figure name="e3" id="e3" embedded-service="youtube" data-src="https://www.youtube.com/watch?v=abc">
                    <div data-name="embedContainer"><iframe src="https://www.youtube.com/embed/abc"></iframe></div>
                    <figcaption>動画の説明</figcaption>
                  </figure>
                  <figure name="e4" id="e4" embedded-service="twitter" data-src="https://twitter.com/note/status/1">
                    <div data-name="embedContainer"><div><span><blockquote><p>ポストの本文</p>— note <a href="https://twitter.com/note/status/1">January 1, 2026</a></blockquote></span></div></div>
                  </figure>
                </div>
              </div>
            </div>
            <div id="note-paywall" class="note-paywall"><p>ここから先は有料部分です</p></div>
            <div><section><h2>この記事が参加している募集</h2><ul><li><a href="https://note.com/contest/x"># 募集</a></li></ul></section></div>
            <div><ul><li><a href="https://note.com/hashtag/tag"># タグ</a></li></ul></div>
            <footer><p>著者のプロフィール</p></footer>
          </article>
          <div><section><h2>ピックアップされています</h2></section><div><h2>あなたへのおすすめ</h2></div></div>
        </div>
      </main>
    </body></html>
    """

    md = extract_markdown(html, url="https://note.com/creator/n/nabcdef012345")
    meta = extract_page_metadata(html, md)

    assert md.startswith("# noteの記事タイトル\n\n最初の段落です。\n\n## 見出し\n\n`**` で太字にします。\n\n")
    assert meta.title == "noteの記事タイトル"
    assert meta.description == "note の記事の説明"
    assert '<img src="https://assets.st-note.com/img/1.png?width=1200" alt="図1">\n\n図の説明' in md
    assert "- 親\n  - 子" in md
    assert "[https://note.com/creator/n/n0123456789ab](https://note.com/creator/n/n0123456789ab)" in md
    assert "[カードのタイトル](https://example.com/card)" in md
    assert "[https://www.youtube.com/watch?v=abc](https://www.youtube.com/watch?v=abc)\n\n動画の説明" in md
    assert "> ポストの本文" in md
    for chrome in (
        "見出し画像",
        "著者名",
        "目次",
        "カードの説明文",
        "有料部分",
        "募集",
        "タグ",
        "プロフィール",
        "おすすめ",
    ):
        assert chrome not in md
    assert "\\\n\n" not in md
    assert not md.endswith("\\")


def test_extract_markdown_finds_note_embed_urls_without_data_src():
    html = """
    <html><body><main><div class="note-common-styles__textnote-body">
      <figure embedded-service="note" data-src="null">
        <div><iframe data-src="https://note.com/embed/notes/n1"></iframe><a href="https://note.com/creator/n/n1"></a></div>
      </figure>
      <figure embedded-service="oembed" data-src="null"><div><iframe src="https://player.example.com/v/1"></iframe></div></figure>
      <figure embedded-service="unknown" data-src="javascript:void(0)"><div></div></figure>
      <figure embedded-service="text">Embed that rendered its own text</figure>
    </div></main></body></html>
    """

    md = extract_markdown(html)

    assert md == (
        "[https://note.com/creator/n/n1](https://note.com/creator/n/n1)\n\n"
        "[https://player.example.com/v/1](https://player.example.com/v/1)\n\n"
        "Embed that rendered its own text"
    )


def test_extract_markdown_falls_back_to_main_when_a_page_has_several_note_bodies():
    html = """
    <html><body><main>
      <div class="note-common-styles__textnote-body"><p>First post.</p></div>
      <div class="note-common-styles__textnote-body"><p>Second post.</p></div>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert md == "First post.\n\nSecond post."


def test_extract_markdown_keeps_all_posts_when_multiple_znc_exist_outside_discuss():
    html = """
    <html><body><main>
      <h1>Scrap Title</h1>
      <div class="znc"><p>First scrap entry.</p></div>
      <div class="znc"><p>Second scrap entry.</p></div>
    </main></body></html>
    """

    md = extract_markdown(html)

    assert "First scrap entry." in md
    assert "Second scrap entry." in md


def test_extract_page_metadata_skips_emoji_only_lines_for_description():
    html = "<html><head><title>Guide</title></head><body></body></html>"
    md = "👩‍💻\n\n# Guide\n\nReal summary sentence."

    meta = extract_page_metadata(html, md)

    assert meta.title == "Guide"
    assert meta.description == "Real summary sentence."


def test_extract_markdown_strips_material_and_google_ligature_icon_fonts():
    html = """
    <html><body><main>
      <h1><span class="google-material-icons" aria-hidden="true">rocket_launch</span>Guide</h1>
      <div class="main-content">
        <span aria-hidden="true" class="icon material-symbols-outlined notranslate"> lightbulb </span>
        <div class="body"><div class="message"><div callout-content-text=""><p>Choice questions always distribute probability.</p></div></div></div>
      </div>
      <div class="admonition">
        <p class="admonition-title"><span class="material-icons-outlined" aria-hidden="true">warning</span>Caution</p>
        <p>Check the <a href="https://example.com/docs">API docs <span class="material-icons">open_in_new</span></a><a href="https://example.com/copy"><span class="google-symbols">content_copy</span></a>.</p>
      </div>
      <div class="tabs-container">
        <ul role="tablist">
          <li role="tab"><span class="material-symbols-rounded">terminal</span>CLI</li>
          <li role="tab"><span class="material-symbols-sharp">code</span>SDK</li>
        </ul>
        <div>
          <div role="tabpanel"><p>Run CLI.</p></div>
          <div role="tabpanel" hidden><p>Use SDK.</p></div>
        </div>
      </div>
      <p><span class="material-icons-round">info</span><span class="material-icons-sharp">check</span><span class="material-icons-two-tone">star</span>Clean text.</p>
    </main></body></html>
    """

    md = extract_markdown(html)
    meta = extract_page_metadata(html, "")

    assert meta.title == "Guide"
    assert "# Guide" in md
    assert "Choice questions always distribute probability." in md
    assert "> **Caution**\n>\n> Check the [API docs](https://example.com/docs)" in md
    assert "**CLI**\n\nRun CLI." in md
    assert "**SDK**\n\nUse SDK." in md
    assert "Clean text." in md
    for glyph in (
        "rocket_launch",
        "lightbulb",
        "warning",
        "open_in_new",
        "content_copy",
        "terminal",
        "code",
        "info",
        "check",
        "star",
    ):
        assert glyph not in md
    assert "example.com/copy" not in md


def test_extract_markdown_handles_microsoft_learn_chrome_and_alerts():
    html = """
    <html><head><title>XAML overview - Windows apps | Microsoft Learn</title></head><body>
      <main id="main" role="main" class="layout-body-main" data-bi-name="content">
        <div data-main-column="">
          <div>
            <div id="article-header" class="background-color-body margin-bottom-xs display-none-print">
              <nav aria-label="Breadcrumb"><ol><li><a href="/">Learn</a></li></ol></nav>
              <div id="article-header-page-actions">
                <details class="language popover popover-right">
                  <summary><span>C#</span></summary>
                  <div class="language-selector popover-content">
                    <ul><li><button type="button">C#</button></li><li><button type="button">C++/WinRT</button></li></ul>
                  </div>
                </details>
                <details id="article-header-page-actions-overflow" class="popover popover-right">
                  <summary aria-label="More actions"></summary>
                  <div class="popover-content">
                    <a href="https://github.com/MicrosoftDocs/windows-dev-docs/blob/main/xaml-overview.md">Edit</a>
                    <hr>
                  </div>
                </details>
              </div>
            </div>
            <div class="content"><h1>XAML overview</h1></div>
            <div class="content">
              <p>XAML is a declarative markup language.</p>
              <div class="alert is-primary is-hidden moniker-display-boilerplate">
                <p class="alert-title">Important</p>
                <p>Prerelease notice.</p>
              </div>
              <div class="alert is-info">
                <p class="alert-title"><span aria-hidden="true" class="icon"></span>Note</p>
                <p>C# and C++/WinRT are supported.</p>
              </div>
              <div class="code-block-header" data-code-block-header="">
                <details class="code-block-header-language language popover popover-left display-none-print">
                  <summary><span>C#</span></summary>
                  <div class="popover-content"><button type="button">C#</button></div>
                </details>
                <span class="code-block-header-language">C#</span>
                <button type="button">Copy</button>
              </div>
              <pre data-language="csharp"><code>var x = 1;</code></pre>
              <details>
                <summary>Additional details</summary>
                <p>Real collapsible content.</p>
              </details>
            </div>
            <section class="feedback-section display-none-print" data-open-source-feedback-section="">
              <p>Collaborate with us on GitHub</p>
            </section>
            <section id="site-user-feedback-footer" class="display-none-print">
              <h2>Feedback</h2>
              <p>Was this page helpful?</p>
            </section>
          </div>
          <div id="ms--additional-resources-mobile" class="display-none-print">
            <h2>Additional resources</h2>
            <p>Training</p>
          </div>
          <div id="article-metadata-footer" class="page-metadata-container">
            <hr>
            <ul><li>Last updated on 07/27/2026</li></ul>
          </div>
        </div>
      </main>
    </body></html>
    """
    generic_article_header_html = """
    <html><body><main>
      <div id="article-header"><h1>Generic Article</h1></div>
      <p>Body text.</p>
    </main></body></html>
    """

    md = extract_markdown(html, url="https://learn.microsoft.com/en-us/windows/apps/xaml-overview")
    generic_md = extract_markdown(generic_article_header_html)

    assert md.startswith("# XAML overview\n\nXAML is a declarative markup language.")
    assert "> **Note**\n>\n> C# and C++/WinRT are supported." in md
    assert "```csharp\nvar x = 1;\n```" in md
    assert "<details>\n<summary>Additional details</summary>\n\nReal collapsible content.\n\n</details>" in md
    assert md.count("<details>") == 1
    assert "\nC#\n\n```csharp" not in md
    for noise in (
        "Edit",
        "Prerelease notice",
        "Collaborate with us on GitHub",
        "Was this page helpful?",
        "Additional resources",
        "Last updated on",
    ):
        assert noise not in md
    assert generic_md == "# Generic Article\n\nBody text."


def test_extract_markdown_prefers_light_dom_container_over_shadow_dom_widgets():
    html = """
    <html><body>
      <floating-widget>
        <div data-crwl2md-shadow="">
          <main data-crwl2md-shadow=""><h1>Floating Widget</h1><p>Ignore me.</p></main>
        </div>
      </floating-widget>
      <div class="wy-nav-content">
        <div role="main" class="document">
          <div itemprop="articleBody">
            <h1>Best practices</h1>
            <p>Real Sphinx documentation body.</p>
          </div>
        </div>
      </div>
      <readthedocs-flyout>
        <div class="floating container bottom-right" data-crwl2md-shadow="">
          <main class="closed" data-crwl2md-shadow="">
            <dl data-crwl2md-shadow=""><dt data-crwl2md-shadow="">Languages</dt><dd data-crwl2md-shadow=""><a href="/en/">en</a></dd></dl>
          </main>
        </div>
      </readthedocs-flyout>
    </body></html>
    """

    md = extract_markdown(html, url="https://docs.godotengine.org/en/stable/tutorials/best_practices/index.html")
    meta = extract_page_metadata(html, md)

    assert md == "# Best practices\n\nReal Sphinx documentation body."
    assert meta.title == "Best practices"
    assert meta.description == "Real Sphinx documentation body."


def test_extract_markdown_keeps_slotted_light_dom_main_and_falls_back_to_shadow_dom_app():
    slotted_html = """
    <html><body>
      <floating-widget><main data-crwl2md-shadow=""><p>Widget</p></main></floating-widget>
      <app-shell>
        <div class="layout" data-crwl2md-shadow="">
          <main><h1>Slotted Docs</h1><p>Projected from light DOM.</p></main>
        </div>
      </app-shell>
    </body></html>
    """
    shadow_app_html = """
    <html><body>
      <docs-app>
        <div class="shell" data-crwl2md-shadow="">
          <main data-crwl2md-shadow=""><h1>Shadow App</h1><p>Rendered inside Shadow DOM.</p></main>
        </div>
      </docs-app>
    </body></html>
    """
    unique_article_html = """
    <html><body>
      <article><h1>Blog Post</h1><p>Light-DOM article.</p></article>
      <floating-widget><article data-crwl2md-shadow=""><p>Widget card.</p></article></floating-widget>
    </body></html>
    """

    assert extract_markdown(slotted_html) == "# Slotted Docs\n\nProjected from light DOM."
    assert extract_markdown(shadow_app_html) == "# Shadow App\n\nRendered inside Shadow DOM."
    assert extract_markdown(unique_article_html) == "# Blog Post\n\nLight-DOM article."


def test_extract_markdown_ignores_readthedocs_widgets_even_without_shadow_marker_or_landmarks():
    local_saved_html = """
    <html><body>
      <div role="main" class="document">
        <h1>Local Sphinx Page</h1>
        <p>Saved without shadow markers.</p>
      </div>
      <readthedocs-flyout>
        <div class="floating"><main class="closed"><dl><dt>Versions</dt><dd>stable</dd></dl></main></div>
      </readthedocs-flyout>
    </body></html>
    """
    no_landmark_rtd_html = """
    <html><body>
      <div class="body">
        <h1>Legacy Sphinx Page</h1>
        <p>No main landmark in light DOM.</p>
      </div>
      <readthedocs-flyout>
        <div data-crwl2md-shadow=""><main class="closed" data-crwl2md-shadow=""><p>Flyout menu</p></main></div>
      </readthedocs-flyout>
      <readthedocs-search class="raised floating">
        <div data-crwl2md-shadow=""><p data-crwl2md-shadow="">Search modal</p></div>
      </readthedocs-search>
      <div class="rst-versions" role="note"><p>Read the Docs v: stable</p></div>
    </body></html>
    """

    assert extract_markdown(local_saved_html) == "# Local Sphinx Page\n\nSaved without shadow markers."
    assert extract_markdown(no_landmark_rtd_html) == "# Legacy Sphinx Page\n\nNo main landmark in light DOM."


def test_extract_markdown_strips_godot_and_sphinx_rtd_chrome_and_self_permalinks():
    html = """
    <html><body>
      <div role="main" class="document">
        <div itemprop="articleBody">
          <section id="node">
            <h1>Node<a class="headerlink" href="#node" title="Link to this heading">\uf0c1</a></h1>
            <p class="classref-signal" id="class-node-signal-ready">
              <strong>ready</strong>() <a class="reference internal" href="#class-node-signal-ready"><span class="std std-ref">🔗</span></a>
            </p>
            <p id="p1">See <a href="#other">🔗</a> and <a href="#p1">docs</a>.</p>
            <div class="rst-footer-buttons" role="navigation">
              <a href="prev.html">Previous</a>
              <a href="next.html">Next</a>
            </div>
          </section>
          <div id="godot-giscus">
            <div class="rst-footer-buttons" role="navigation">
              <a href="prev.html">Previous</a>
              <a href="next.html">Next</a>
            </div>
            <hr>
            <h2>User-contributed notes</h2>
            <p><em>Please read the User-contributed notes policy before submitting a comment.</em></p>
          </div>
        </div>
        <footer><p>Built with Sphinx</p></footer>
      </div>
    </body></html>
    """

    md = extract_markdown(html, url="https://docs.godotengine.org/en/stable/classes/class_node.html")

    assert md == "# Node\n\n**ready**()\n\nSee [🔗](#other) and [docs](#p1)."


def test_extract_markdown_separates_bare_image_from_following_blockquote():
    html = """
    <html><body><main>
      <section>
        <p>Before</p>
        <img src="/img/diagram.png" alt="Diagram">
        <div class="admonition note">
          <p class="admonition-title">Note</p>
          <p>After image.</p>
        </div>
        <table>
          <thead><tr><th>Quote</th></tr></thead>
          <tbody><tr><td><blockquote>Inline</blockquote></td></tr></tbody>
        </table>
      </section>
    </main></body></html>
    """

    md = extract_markdown(html, url="https://example.com/guide/")

    assert (
        'Before\n\n<img src="https://example.com/img/diagram.png" alt="Diagram">\n\n> **Note**\n>\n> After image.' in md
    )
    assert "| Inline |" in md


def test_extract_sidebar_links_supports_sphinx_rtd_sidebar_and_current_hash_link():
    sphinx_html = """
    <html><body>
      <nav class="wy-nav-side">
        <ul>
          <li class="toctree-l1 current">
            <a class="reference internal current" href="#">Best practices</a>
            <ul>
              <li class="toctree-l2"><a class="reference internal" href="introduction_best_practices.html">Introduction</a></li>
              <li class="toctree-l2"><a class="reference internal" href="scene_organization.html">Scene organization</a></li>
            </ul>
          </li>
        </ul>
      </nav>
      <nav class="wy-nav-top"><a href="../../index.html">Godot</a></nav>
      <shadow-widget>
        <aside data-crwl2md-shadow=""><nav data-crwl2md-shadow=""><a href="/wrong">Wrong</a></nav></aside>
      </shadow-widget>
      <readthedocs-flyout><nav><a href="/flyout">Flyout</a></nav></readthedocs-flyout>
    </body></html>
    """
    parent_toggle_html = """
    <html><body>
      <aside><nav>
        <ul>
          <li class="active">
            <a href="#">Category</a>
            <ul>
              <li><a href="/docs/intro">Intro</a></li>
              <li class="active"><a href="#">Current</a></li>
              <li><a href="/docs/next">Next</a></li>
            </ul>
          </li>
        </ul>
      </nav></aside>
    </body></html>
    """
    shadow_only_sidebar_html = """
    <html><body>
      <docs-app>
        <aside data-crwl2md-shadow="">
          <nav data-crwl2md-shadow=""><a href="/docs/a">A</a><a href="/docs/b">B</a></nav>
        </aside>
      </docs-app>
    </body></html>
    """

    sphinx_links = extract_sidebar_links(
        sphinx_html, "https://docs.godotengine.org/en/stable/tutorials/best_practices/index.html"
    )
    toggle_links = extract_sidebar_links(parent_toggle_html, "https://example.com/docs/current")
    shadow_links = extract_sidebar_links(shadow_only_sidebar_html, "https://example.com/docs/a")

    assert sphinx_links == [
        "https://docs.godotengine.org/en/stable/tutorials/best_practices/index.html",
        "https://docs.godotengine.org/en/stable/tutorials/best_practices/introduction_best_practices.html",
        "https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html",
    ]
    assert toggle_links == [
        "https://example.com/docs/intro",
        "https://example.com/docs/current",
        "https://example.com/docs/next",
    ]
    assert shadow_links == ["https://example.com/docs/a", "https://example.com/docs/b"]
