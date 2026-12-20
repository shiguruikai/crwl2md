# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.0] - 2026-12-20

### Added

- Extract the title and body of note articles, dropping the header image, author bar, paywall, hashtags, and recommendations, and turn embedded note articles, link cards, and videos into links.

### Changed

- Unwrap images that link to their own URL without a link title (such as lightbox links), keeping only the image.
- Drop the blank line between a list item's paragraph and its nested list (`<li><p>Item</p><ul>`), which made the whole list loose.

### Fixed

- Fix line breaks at the start or end of a paragraph, or next to a block, appearing as stray backslashes, and a line break at the end of bold or italic text breaking the emphasis.
- Fix backslashes showing up inside inline code formed by backticks typed in the page text.
- Fix page titles and descriptions dropping the text of inline code that contains `*` or `_`.
- Fix a nested list rendering as plain text when its list item starts with an image on a line of its own.
- Fix Read the Docs sites (such as Godot Docs) and pages with floating Shadow DOM widgets outputting only the widget instead of the page body when the widget's Shadow DOM contains a `<main>` element.
- Strip Read the Docs overlay widgets (`<readthedocs-*>`, `.rst-versions`), Sphinx Read the Docs footer pagination (`.rst-footer-buttons`), Godot user-contributed notes (`#godot-giscus`), and self-referential symbol-only permalink icons (such as `🔗`).
- Fix `index.md` placing the current Sphinx page at the end when the sidebar links to it with `href="#"`.
- Fix blockquotes and admonitions immediately following a standalone image rendering without the blank line CommonMark requires.

## [0.3.0] - 2026-12-05

### Added

- Add `CrawlSummary.failed_toc_files`, which lists the `index.md` files that could not be written; the CLI prints them after a crawl.

### Fixed

- Fix `crawl` following links to subdomains or other ports of the seed host (such as `v2.example.com` or `example.com:8443`); crawling them now needs a full-URL `--include` pattern.
- Fix `crawl` missing pages, or fetching them twice, when URLs contain non-ASCII characters.
- Fix seed URLs with an explicit default port (such as `https://example.com:443/docs/`) treating every other page as out of scope.
- Fix `--include` / `--exclude` globs and plain text not matching when the host, port, internationalized domain name, or percent-encoding is spelled differently from the URL.
- Fix full-URL regular expressions and wildcard-host globs in `--include` (such as `^https://api\.example\.org/` or `https://*.example.com/**`) never admitting other hosts.
- Fix `index.md` losing the sidebar order with non-ASCII URLs, an internationalized domain name, or an explicit default port.
- Fix pages failing to convert when an image `srcset` starts with a comma, and image URLs being cut at commas inside `srcset` URLs.
- Fix nested admonitions and admonitions inside blockquotes losing their labels, and Starlight / Zenn `<aside>` callouts inside them being dropped.
- Keep collapsed content marked `hidden="until-found"` instead of dropping it as hidden UI.
- Escape tag names written as text (such as `<script>`) in Markdown prose and `index.md` so that they are not rendered as raw HTML.
- Fix `crawl` aborting without saving any file when a URL segment exceeds the file name length limit; such segments are now shortened, and files that still cannot be written are reported as failed.
- Fix `index.md` treating a crawled page named `overview` as its directory's overview page.
- Fix directories whose names differ only in letter case overwriting each other's `index.md` on Windows and macOS.
- Fix the built-in content-ready wait checking a different container from the one converted on Zenn scraps and pages with nested `<article>` elements.

## [0.2.0] - 2026-11-24

### Changed

- Flatten open Shadow DOM trees automatically by default; keep `--flatten-shadow-dom` / `flatten_shadow_dom=True` to also expose and flatten closed Shadow DOM trees.

### Fixed

- Fix `--flatten-shadow-dom` corrupting HTML tag literals and `<`, `>`, `&` characters in text and code blocks due to unescaped text-node serialization in Crawl4AI.
- Strip Microsoft Learn header action bars, popover menus, code block headers, hidden boilerplate, and feedback footers, and convert `.alert` callouts to blockquotes.
- Suppress Crawl4AI's compile-time `SyntaxWarning` (`'return' in a 'finally' block` in `crawl4ai/content_scraping_strategy.py`) on Python 3.14+ during CLI execution.

### Security

- Raise dependency floors to `crawl4ai>=0.9.6` and `playwright>=1.64.1` to include Crawl4AI 0.9.6 security fixes (CVE-2026-111497).

## [0.1.0] - 2026-11-21

### Added

- CLI commands `setup`, `convert`, and `crawl` (also invocable via `python -m crwl2md`).
- DOM-based HTML-to-Markdown extraction targeting main content on Docusaurus, MkDocs Material, VitePress, MDN, Qiita, Zenn, and generic sites, preserving code fence languages, admonitions, ARIA tab panels, KaTeX math, GFM task lists, `<details>` elements, tables, and definition lists.
- Site crawling powered by Crawl4AI (Playwright / Chromium) with BFS scope filtering (`--include`, `--exclude`, `--allow-all-paths`, `--max-depth`, `--max-pages`), rate control (`--delay`, `--concurrency`), `--respect-robots`, authentication (`--storage-state`, `--user-data-dir`, `--header`), `--proxy`, `--stealth`, `--headed`, `--wait-for`, `--wait-for-timeout`, `--scan-full-page`, and `--flatten-shadow-dom`.
- Internal link rewriting to relative `.md` paths, hierarchical `index.md` TOC generation ordered by sidebar DOM, and optional YAML frontmatter (`--frontmatter`, `--frontmatter-fields`).
- Public Python API (`extract_markdown`, `convert_single`, `convert_single_sync`, `crawl_site`, `crawl_site_sync`, `CrawlConfig`, `CrawlSummary`, `install_browser`, `BrowserNotInstalledError`).
- Agent Skill for AI coding agents in `skills/crwl2md/SKILL.md`.

[unreleased]: https://github.com/shiguruikai/crwl2md/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/shiguruikai/crwl2md/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/shiguruikai/crwl2md/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/shiguruikai/crwl2md/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/shiguruikai/crwl2md/releases/tag/v0.1.0
