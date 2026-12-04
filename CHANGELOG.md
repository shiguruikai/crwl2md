# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Add `CrawlSummary.failed_toc_files`, which lists the `index.md` files that could not be written; the CLI prints them at the end of a crawl.

### Fixed

- Fix `crawl` following links to subdomains of the seed host (such as `v2.example.com` for `example.com`) when the scope covered the whole host or came from `--allow-all-paths` or a host-relative `--include`; subdomains now need a full-URL `--include` pattern.
- Fix `crawl` stopping after the seed page, or discarding fetched pages as out of scope, when URLs contain non-ASCII characters, because Chromium reports them percent-encoded while links keep them raw; such pages could also be fetched twice and appear out of sidebar order in `index.md`.
- Fix `crawl` following links to other ports of the seed host, such as `localhost:4000` from a `localhost:3000` seed.
- Fix `--include` / `--exclude` globs and plain text not matching when they spell the host in uppercase or with a default port, use an internationalized domain name, or use lowercase or mixed percent-encoding.
- Fix seed URLs with an explicit default port (such as `https://example.com:443/docs/`) treating every other page as out of scope.
- Fix `index.md` ignoring the sidebar order when the seed URL has an internationalized domain name or an explicit default port.
- Fix full-URL regular expressions in `--include` (such as `^https://api\.example\.org/`) never matching pages on the host they name.
- Fix pages failing to convert when an image `srcset` starts with a comma, and image URLs being cut at commas inside `srcset` URLs (such as Cloudinary `w_100,h_100`).
- Fix nested admonitions and admonitions inside blockquotes losing their bold label, and nested Starlight / Zenn `<aside>` callouts being dropped.
- Keep collapsed content marked `hidden="until-found"` instead of dropping it as hidden UI.
- Escape tag names written as text (such as `&lt;script&gt;`) in Markdown prose and `index.md` entries so that they are not rendered as raw HTML.
- Fix `crawl` aborting without writing any file when a URL segment exceeds the file name length limit; long segments are now shortened with a hash suffix, and a page that still cannot be written is listed as failed instead.
- Fix `index.md` treating a crawled page named `overview` as its directory's overview page, which replaced the directory's title and description with that page's.
- Fix directories whose names differ only in letter case overwriting each other's `index.md` on Windows and macOS; they now share the first spelling.
- Fix the built-in content-ready wait checking a different container from the one converted on Zenn scraps and pages with nested `<article>` elements, which could make it wait until the timeout or stop before the content rendered.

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

[unreleased]: https://github.com/shiguruikai/crwl2md/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/shiguruikai/crwl2md/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/shiguruikai/crwl2md/releases/tag/v0.1.0
