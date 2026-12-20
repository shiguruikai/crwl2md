from __future__ import annotations

import copy
import html as html_lib
import json
import re
import unicodedata
from typing import Any, NamedTuple, cast
from urllib.parse import unquote, urljoin, urlparse

from bs4 import BeautifulSoup, Tag
from bs4.element import Comment, NavigableString, PageElement
from markdownify import MarkdownConverter
from pydantic import BaseModel

from crwl2md.markdown_code import (
    UNESCAPED_LT_PREFIX,
    code_span_ranges,
    escape_html_tag_starts,
    iter_lines_with_code_flag,
)
from crwl2md.urls import canonicalize_url, url_host


class MainContainerRule(NamedTuple):
    """A CSS selector for the main content container, shared by extraction and the crawler's content wait."""

    selector: str
    # Containers that a page may repeat (such as one per post) are used only when exactly one matches.
    unique: bool = False


# Ordered from framework-specific content containers to generic HTML/ARIA landmarks, falling back to <body>:
# - .theme-doc-markdown: Docusaurus article body (excludes breadcrumbs, TOC, and pagination inside <main>).
# - .md-content: MkDocs Material / Zensical content column (excludes .md-sidebar inside <main class="md-main">).
# - .vp-doc: VitePress rendered Markdown container (excludes .VPDocFooter and .VPDocAside inside <main>).
# - .it-MdContent: Qiita article Markdown body (excludes action bars, hidden modals, and signup CTAs).
# - .znc: Zenn article Markdown body outside `#discuss` (excludes floating actions, metadata chrome, and comments);
#   Zenn scraps have one per post and fall through so that no post is dropped.
# - .note-common-styles__textnote-body: note article body (excludes the header image, author bar, paywall, hashtags,
#   and recommendations); a page with several falls through so that none is dropped.
# - main: Standard HTML5 main landmark (MDN <main id="content">, generic docs).
# - [role="main"]: ARIA main landmark (MkDocs default theme <div role="main">, Sphinx themes).
# - article: Fallback for blog/article pages without a main landmark when one top-level <article> exists.
# The browser also evaluates these selectors with `querySelectorAll`, so they must stay standard CSS.
MAIN_CONTAINER_RULES: tuple[MainContainerRule, ...] = (
    MainContainerRule(".theme-doc-markdown"),
    MainContainerRule(".md-content"),
    MainContainerRule(".vp-doc"),
    MainContainerRule(".it-MdContent"),
    MainContainerRule(".znc:not(#discuss .znc)", unique=True),
    MainContainerRule(".note-common-styles__textnote-body", unique=True),
    MainContainerRule("main"),
    MainContainerRule('[role="main"]'),
    MainContainerRule("article:not(article article)", unique=True),
)

# Attribute stamped by `_FLATTEN_SHADOW_DOM_JS` on elements serialized from inside a ShadowRoot so container and
# sidebar selection can prefer light-DOM landmarks before falling back to Shadow DOM apps.
SHADOW_DOM_ATTR = "data-crwl2md-shadow"

# Non-content HTML elements inside main containers across tested documentation frameworks:
# - nav, footer: In-page navigation (breadcrumbs, pagination, footers) inside <main> (Docusaurus, VitePress, Zensical).
# - aside: Secondary sidebars, TOC panels, and announcement banners (MDN .layout__right-sidebar, VitePress, Zensical).
# - script, style, noscript, template: Embedded scripts, CSS, and Web Component shadow-DOM templates (MDN <mdn-*>).
# - svg: Inline UI icon graphics (copy, search, external link, and theme icons; <img src="...svg"> is preserved).
# - button: Interactive UI controls such as copy-code and "Back to top" buttons (Docusaurus, VitePress, Zensical).
_UNWANTED_TAGS: tuple[str, ...] = (
    "nav",
    "footer",
    "aside",
    "script",
    "style",
    "noscript",
    "svg",
    "button",
    "template",
)

# Framework-specific UI chrome and metadata blocks verified on live documentation sites:
# - .breadcrumbs, [aria-label*="breadcrumb" i]: Breadcrumb trails (Docusaurus).
# - .pagination-nav, .rst-footer-buttons: Prev/next page navigation blocks (Docusaurus, Sphinx RTD theme).
# - .rst-versions: Classic Read the Docs floating version switcher (Sphinx RTD theme).
# - #godot-giscus: Godot Docs user-contributed notes widget and policy banner embedded inside the article body.
# - .table-of-contents, .theme-doc-toc-mobile, .theme-doc-toc-desktop, .toc: In-page TOCs (Docusaurus, MkDocs).
# - .theme-edit-this-page, .theme-doc-footer: Edit links and doc footers (Docusaurus).
# - .md-content__button: Action icon buttons ("Edit this page", "Copy as Markdown") inside content (Zensical / Material).
# - .VPDocFooter, .edit-link: Page footer and GitHub edit link (VitePress).
# - .translation-banner, .article-footer: Localization banner and feedback/last-modified footer (MDN).
# - #article-header.display-none-print, details.popover: Article action bars and dropdown popovers (Microsoft Learn).
# - .code-block-header, .example-header, [class*="language-"] > span.lang: Code block headers that duplicate fence tags (Microsoft Learn, MDN, VitePress).
# - .feedback-section[data-open-source-feedback-section], #site-user-feedback-footer, #ms--additional-resources-mobile,
#   #article-metadata-footer: GitHub collaboration, feedback, recommendations, and last-updated footers (Microsoft Learn).
# - .hash-link, .headerlink, .header-anchor: Heading permalink icons (Docusaurus, MkDocs / Zensical, VitePress).
# - .sr-only, .visually-hidden, .is-hidden, [hidden]: Screen-reader-only utility text and hidden DOM nodes (VitePress, MDN, Zensical, Microsoft Learn).
#   Inactive tab panels are also `hidden` but hold real content, so they are kept and labeled by `_label_tab_panels`.
#   `hidden="until-found"` marks collapsed content that find-in-page reveals, so it is kept as well.
# - dialog:not([open]), [role="tooltip"]: Closed native modal dialogs and floating hover tooltips (Qiita, generic apps).
_UNWANTED_SELECTORS: tuple[str, ...] = (
    ".breadcrumbs",
    '[aria-label*="breadcrumb" i]',
    ".pagination-nav",
    ".rst-footer-buttons",
    ".rst-versions",
    "#godot-giscus",
    ".table-of-contents",
    ".theme-doc-toc-mobile",
    ".theme-doc-toc-desktop",
    ".toc",
    ".theme-edit-this-page",
    ".theme-doc-footer",
    ".md-content__button",
    ".VPDocFooter",
    ".edit-link",
    ".translation-banner",
    ".article-footer",
    "#article-header.display-none-print",
    "details.popover",
    ".code-block-header",
    ".feedback-section[data-open-source-feedback-section]",
    "#site-user-feedback-footer",
    "#ms--additional-resources-mobile",
    "#article-metadata-footer",
    ".example-header",
    '[class*="language-"] > span.lang',
    ".hash-link",
    ".headerlink",
    ".header-anchor",
    ".sr-only",
    ".visually-hidden",
    '.is-hidden:not([role="tabpanel"])',
    '[hidden]:not([role="tabpanel"]):not([hidden="until-found" i])',
    "dialog:not([open])",
    '[role="tooltip"]',
)

# Ligature icon font classes whose text nodes are glyph names (e.g. "lightbulb", "open_in_new"), not prose.
_ICON_FONT_SELECTORS: tuple[str, ...] = (
    ".material-symbols-outlined",
    ".material-symbols-rounded",
    ".material-symbols-sharp",
    ".material-icons",
    ".material-icons-outlined",
    ".material-icons-round",
    ".material-icons-sharp",
    ".material-icons-two-tone",
    ".google-symbols",
    ".google-material-icons",
)

# Ordered sidebar navigation selectors for TOC page ordering:
# - aside nav, .VPSidebar: Standard <aside><nav> and VitePress sidebar (Docusaurus, VitePress, MDN).
# - nav.menu: Docusaurus standalone sidebar nav (<nav class="menu">).
# - .md-sidebar--primary: MkDocs Material / Zensical primary left navigation sidebar.
# - .wy-nav-side: Sphinx Read the Docs theme primary left navigation sidebar.
# - .bs-sidebar, .bd-sidebar, .sidebar: MkDocs default theme, PyData Sphinx theme, and generic sidebar containers.
# - aside, nav: Generic fallbacks when no framework-specific sidebar container is present.
_SIDEBAR_SELECTORS: tuple[str, ...] = (
    "aside nav",
    "nav.menu",
    ".md-sidebar--primary",
    ".VPSidebar",
    ".wy-nav-side",
    ".bs-sidebar",
    ".bd-sidebar",
    ".sidebar",
    "aside",
    "nav",
)

# Matches Prism/Shiki/Highlight.js `language-*`, GitHub `highlight-source-*`, and Sphinx `highlight-*` class names.
_CODE_LANG_CLASS_RE = re.compile(r"^(?:language|highlight-source|highlight)-([a-zA-Z0-9_+-]+)$")
# `lang-*` doubles as a UI-locale class on page wrappers (`lang-ja`), so it is honored only on <pre>/<code> themselves.
_CODE_LANG_SHORT_CLASS_RE = re.compile(r"^lang-([a-zA-Z0-9_+-]+)$")
# Sphinx emits `highlight-default` / `highlight-none`, and Highlight.js emits `language-undefined`, when no language is set.
_NON_LANGUAGE_NAMES = frozenset({"default", "none", "null", "plain", "plaintext", "text", "txt", "undefined"})
# Matches empty or symbol-only permalink anchors (\u200b in Docusaurus/VitePress, #/¶ in Zensical, \uf0c1 in MkDocs/Sphinx,
# and 🔗 in Godot class reference signatures).
_HEADING_ANCHOR_TEXT_RE = re.compile(r"^[\u200b#\u00b6\uf0c1\U0001f517\ufe0e\ufe0f\s]*$")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
# An odd run of backslashes before `<` marks literal text that `escape_html_tag_starts` kept from becoming a tag; the
# even run in front of a real tag is captured so that removing the tag keeps it.
_HTML_IMG_TAG_RE = re.compile(rf"({UNESCAPED_LT_PREFIX})<img\b[^>]*>", re.IGNORECASE)
_SUB_SUP_TAG_RE = re.compile(rf"({UNESCAPED_LT_PREFIX})</?(?:sub|sup)>", re.IGNORECASE)
# Strips unescaped inline formatting tokens and word-boundary `_` emphasis while preserving `snake_case` identifiers.
_MD_FORMAT_RE = re.compile(r"(?<!\\)[*`~]|(?<![\\\w])_|(?<!\\)_(?!\w)")
# Matches the backslash escapes markdownify adds in front of literal punctuation.
_MD_ESCAPE_RE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!<>|~])")
_ATX_HEADING_RE = re.compile(r"^#{1,6}(?:\s|$)")
_THEMATIC_BREAK_RE = re.compile(r"^(?:[-*_]\s*){3,}$")
_ORDERED_LIST_ITEM_RE = re.compile(r"^\d+[.)]\s")
_BACKTICK_FENCE_RUN_RE = re.compile(r"`{3,}")
_BACKTICK_RUN_RE = re.compile(r"`+")
_UNESCAPED_PIPE_RE = re.compile(r"(?<!\\)\|")
_TASK_CHECKBOX_GAP_RE = re.compile(r"^(\[[ x]\])[ \t]+")
# A list item whose first line is only an `<img>` tag, followed by more lines without a blank line in between.
_LONE_IMG_FIRST_LINE_RE = re.compile(r"\A(<img\b[^<>\n]*>)[ \t]*\n(?=[ \t]*\S)")
# Blank lines before the first code line of a <pre>; the first line's own indentation is kept.
_PRE_LEADING_BLANK_RE = re.compile(r"^[ \n]*\n")
_SRCSET_FIRST_URL_RE = re.compile(r"[\s,]*([^\s,]\S*)")
_HEADING_TAGS: tuple[str, ...] = ("h1", "h2", "h3", "h4", "h5", "h6")
_CODE_LINE_WRAPPER_TAGS = frozenset({"div", "p", "li"})
# Elements that the converter puts on lines of their own, so no <br> is needed to separate them from text. Elements
# that browsers lay out as blocks but markdownify renders inline (<figure>, <address>, <form>) are left out.
_BLOCK_TAGS = frozenset(
    {
        "article",
        "blockquote",
        "caption",
        "dd",
        "details",
        "div",
        "dl",
        "dt",
        "figcaption",
        *_HEADING_TAGS,
        "hr",
        "li",
        "ol",
        "p",
        "pre",
        "section",
        "summary",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "tr",
        "ul",
    }
)
# Elements that the converter outputs even when they contain no text.
_SELF_CONTENT_TAGS = frozenset({"hr", "img", "math"})
_ACTIVE_NAV_CLASS_RE = re.compile(r"(?:^|[\s_-])(?:active|current)(?:$|[\s_-])", re.IGNORECASE)


class PageMetadata(BaseModel):
    """Extracted title and short description for a document page."""

    title: str
    description: str
    description_from_meta: bool = False


def _extract_lang_from_attrs(tag: Tag | None, *, is_code_element: bool) -> str:
    if tag is None:
        return ""

    for attr in ("data-language", "data-lang"):
        val = tag.get(attr)
        if isinstance(val, str) and (cleaned := val.strip()) and cleaned.lower() not in _NON_LANGUAGE_NAMES:
            return cleaned

    classes = tag.get("class")
    if isinstance(classes, list):
        str_classes = [cls for cls in classes if isinstance(cls, str)]
        # When Highlight.js runs in the browser on an unlabeled `<code>`, it sets `data-highlighted="yes"` and
        # appends `hljs` followed by a guessed `language-<auto>` class. An explicit language class already on
        # `<code>` appears before `hljs`; one placed on `<pre>` or a wrapper is picked up from that ancestor.
        if is_code_element and tag.get("data-highlighted") == "yes" and str_classes and str_classes[0] == "hljs":
            return ""

        for i, cls in enumerate(str_classes):
            match = _CODE_LANG_CLASS_RE.match(cls) or (
                _CODE_LANG_SHORT_CLASS_RE.match(cls) if is_code_element else None
            )
            if match and match.group(1).lower() not in _NON_LANGUAGE_NAMES:
                return match.group(1)

            # MDN SyntaxHighlighter emits `class="brush: js notranslate"`, tokenized as ["brush:", "js", ...].
            if cls == "brush:" and i + 1 < len(str_classes):
                next_cls = str_classes[i + 1].strip(";")
                if next_cls and next_cls != "notranslate" and next_cls.lower() not in _NON_LANGUAGE_NAMES:
                    return next_cls

    return ""


def _detect_code_language(el: Tag) -> str:
    # Docusaurus and Shiki often place the language-* class on an outer wrapper up to 3 levels above <pre>.
    code = el.find("code")
    for code_element in (code if isinstance(code, Tag) else None, el):
        if lang := _extract_lang_from_attrs(code_element, is_code_element=True):
            return lang
    parent = el.parent
    for _ in range(3):
        if not isinstance(parent, Tag):
            break
        if lang := _extract_lang_from_attrs(parent, is_code_element=False):
            return lang
        parent = parent.parent
    return ""


def _new_bold_paragraph(soup: BeautifulSoup, text: str) -> Tag:
    paragraph = soup.new_tag("p")
    strong = soup.new_tag("strong")
    strong.string = text
    paragraph.append(strong)
    return paragraph


def _label_tab_panels(container: Tag, soup: BeautifulSoup) -> None:
    # ARIA tab widgets (Docusaurus <Tabs>, Starlight <Tabs>) render every panel but hide the inactive ones.
    # Keep all panels and move each tab label in front of its panel so the variants stay distinguishable.
    for tablist in list(container.select('[role="tablist"]')):
        tabs = tablist.select('[role="tab"]')
        widget = next(
            (parent for parent in tablist.parents if parent.select_one('[role="tabpanel"]') is not None), None
        )
        panels = widget.select('[role="tabpanel"]') if widget is not None else []
        # Nested or lazily rendered widgets do not pair up one-to-one; leave those untouched.
        if not tabs or len(tabs) != len(panels):
            continue
        for tab, panel in zip(tabs, panels, strict=True):
            panel.insert(0, _new_bold_paragraph(soup, re.sub(r"\s+", " ", tab.get_text()).strip()))
        tablist.decompose()


def _is_non_content_widget_tag(tag: Tag) -> bool:
    # Read the Docs injects floating Web Components (`<readthedocs-flyout>`, `<readthedocs-search>`, ...)
    # whose flattened Shadow DOM may include `<main>` or other landmarks that are not page content.
    return tag.name.startswith("readthedocs-")


def _is_inside_non_content_widget(tag: Tag) -> bool:
    return _is_non_content_widget_tag(tag) or any(_is_non_content_widget_tag(parent) for parent in tag.parents)


def _strip_unwanted_dom_elements(container: Tag) -> None:
    # Headers are judged before <nav> removal so that navigation banners are still recognizable.
    for header in list(container.find_all("header")):
        # Preserve title headers (<header><h1>...</h1></header>, <section><header><h2>...) while dropping banners.
        if header.get("role") == "banner" or header.find("nav") is not None or header.find(_HEADING_TAGS) is None:
            header.decompose()

    for el in list(container.find_all(_is_non_content_widget_tag)):
        el.decompose()

    for el in container.find_all(list(_UNWANTED_TAGS)):
        el.decompose()

    for el in container.select(", ".join(_UNWANTED_SELECTORS)):
        el.decompose()

    for heading in container.find_all(_HEADING_TAGS):
        for anchor in list(heading.find_all("a")):
            if _HEADING_ANCHOR_TEXT_RE.match(anchor.get_text()):
                anchor.decompose()
            elif str(anchor.get("href") or "").startswith("#"):
                # MDN wraps heading text in `<a class="heading-anchor" href="#...">Title</a>`; unwrap self-links.
                anchor.unwrap()

    # Icon-only anchors lose their content above and would otherwise render as empty `[](...)` links;
    # self-referential symbol-only permalink anchors (such as Godot class reference `<p id="..."><a href="#...">🔗</a>`)
    # also point to HTML anchors that do not exist in the Markdown output.
    for anchor in list(container.find_all("a")):
        if anchor.find_parent("pre") is not None or anchor.find("img") is not None:
            continue
        text = anchor.get_text()
        if not text.strip("\u200b \t\r\n") or (
            isinstance(anchor.parent, Tag)
            and (parent_id := str(anchor.parent.get("id") or "").strip())
            and str(anchor.get("href") or "").strip() == f"#{parent_id}"
            and _HEADING_ANCHOR_TEXT_RE.match(text)
        ):
            anchor.decompose()


def _is_blank(text: str) -> bool:
    # `str.strip()` also removes no-break and ideographic spaces, which the Markdown cleanup trims from line ends.
    return not text.replace("\u200b", "").strip()


def _has_visible_content(node: PageElement) -> bool:
    if isinstance(node, Comment):
        return False
    if isinstance(node, NavigableString):
        return not _is_blank(str(node))
    if not isinstance(node, Tag) or node.name == "br":
        return False
    if node.name in _SELF_CONTENT_TAGS:
        return True
    if node.name == "input":
        # Only checkboxes inside list items are converted (to task list markers).
        return str(node.get("type") or "").lower() == "checkbox"
    return any(_has_visible_content(child) for child in node.children)


def _is_block(node: PageElement | None) -> bool:
    if not isinstance(node, Tag):
        return False
    # `_normalize_math` leaves display math as a `<math>` marker that is converted to a `$$` block.
    return node.name in _BLOCK_TAGS or (node.name == "math" and node.get("data-crwl2md-display") == "block")


def _depth(tag: Tag) -> int:
    return sum(1 for _ in tag.parents)


def _hoist_edge_line_breaks(breaks: list[Tag], container: Tag) -> None:
    # A <br> at the edge of an inline element (`<b>bold<br></b>`) would break the emphasis markers around it, so it is
    # moved out of the element. Deeper elements go first, so that a moved <br> can leave each enclosing element in turn.
    inline_parents: dict[int, Tag] = {}
    for br in breaks:
        parent = br.parent
        while isinstance(parent, Tag) and parent is not container and parent.name not in _BLOCK_TAGS:
            inline_parents[id(parent)] = parent
            parent = parent.parent

    for element in sorted(inline_parents.values(), key=_depth, reverse=True):
        children = list(element.children)
        visible = [index for index, child in enumerate(children) if _has_visible_content(child)]
        first_visible = visible[0] if visible else len(children)
        last_visible = visible[-1] if visible else len(children)
        for child in children[:first_visible]:
            if isinstance(child, Tag) and child.name == "br":
                element.insert_before(child.extract())
        for child in reversed(children[last_visible + 1 :]):
            if isinstance(child, Tag) and child.name == "br":
                element.insert_after(child.extract())


def _strip_redundant_line_breaks(container: Tag) -> None:
    # A <br> separates lines only between two runs of inline content. At the edge of a block or next to another block
    # it would become a stray backslash in Markdown (note writes `<p><br></p>` for blank lines).
    breaks = [br for br in container.find_all("br") if br.find_parent("pre") is None]
    _hoist_edge_line_breaks(breaks, container)

    # Neighbors are looked up once per parent, as a long run of <br> would make per-break sibling scans quadratic.
    parents = {id(br.parent): br.parent for br in breaks if isinstance(br.parent, Tag)}
    for parent in parents.values():
        children = list(parent.children)
        visible = [_has_visible_content(child) for child in children]
        previous_visible: list[PageElement | None] = []
        last: PageElement | None = None
        for child, is_visible in zip(children, visible, strict=True):
            previous_visible.append(last)
            if is_visible:
                last = child
        following: PageElement | None = None
        for index in range(len(children) - 1, -1, -1):
            child = children[index]
            if isinstance(child, Tag) and child.name == "br":
                before = previous_visible[index]
                if before is None or following is None or _is_block(before) or _is_block(following):
                    child.decompose()
            elif visible[index]:
                following = child


def _unwrap_self_linked_images(container: Tag, base_url: str) -> None:
    # Lightbox links (note `a[data-lightbox]`) point an image at its own URL, which adds nothing to the image.
    for anchor in list(container.find_all("a", href=True)):
        images = anchor.find_all("img")
        if len(images) != 1 or not _is_blank(anchor.get_text()) or not _is_blank(str(anchor.get("title") or "")):
            continue
        href = str(anchor["href"]).strip()
        src = _pick_image_src(images[0])
        if href and src and urljoin(base_url, href) == urljoin(base_url, src):
            anchor.unwrap()


def _tighten_list_items(container: Tag) -> None:
    # `<li><p>Item</p><ul>...</ul></li>` (note, Sphinx) would otherwise get a blank line between the item text and its
    # nested list, which makes the whole list loose.
    for item in container.find_all("li"):
        paragraph, *nested_lists = [child for child in item.children if _has_visible_content(child)] or [None]
        if (
            not isinstance(paragraph, Tag)
            or paragraph.name != "p"
            or not nested_lists
            or not all(isinstance(nested, Tag) and nested.name in ("ul", "ol") for nested in nested_lists)
        ):
            continue
        # CommonMark lets an ordered list interrupt a paragraph only when it starts at 1.
        first_list = nested_lists[0]
        if isinstance(first_list, Tag) and first_list.name == "ol":
            start = str(first_list.get("start") or "").strip()
            if start.isdigit() and int(start) != 1:
                continue
        paragraph.unwrap()


def _enclosing_block(node: PageElement, container: Tag) -> Tag:
    return next(
        (parent for parent in node.parents if parent is container or parent.name in _BLOCK_TAGS),
        container,
    )


def _code_span_content(span: str) -> str:
    fence_length = len(span) - len(span.lstrip("`"))
    content = span[fence_length:-fence_length].replace("\r\n", " ").replace("\n", " ")
    # CommonMark strips one space from each side when both are present and the content is not only spaces.
    if len(content) >= 2 and content[0] == " " and content[-1] == " " and content.strip(" "):
        content = content[1:-1]
    return content


def _convert_typed_code_spans(container: Tag, soup: BeautifulSoup) -> None:
    # Backticks typed as text (note has no inline code) still form code spans in Markdown, which would show the
    # backslash escapes added to the text inside them. Markdown pairs backticks across a whole paragraph, so the spans
    # become <code> elements only when every backtick in the block pairs up within its own text node; the other blocks
    # keep their backticks as escaped text.
    texts_by_block: dict[int, list[NavigableString]] = {}
    for text in container.find_all(string=True):
        if (
            not isinstance(text, NavigableString)
            or isinstance(text, Comment)
            or "`" not in text
            or text.find_parent(["pre", "code", "kbd", "samp"]) is not None
        ):
            continue
        texts_by_block.setdefault(id(_enclosing_block(text, container)), []).append(text)

    for texts in texts_by_block.values():
        ranges_by_text = [code_span_ranges(str(text)) for text in texts]
        # A backslash in front of a backtick escapes it in Markdown, which changes the pairing.
        if any(
            "\\`" in text or sum(text.count("`", start, end) for start, end in ranges) != text.count("`")
            for text, ranges in zip(texts, ranges_by_text, strict=True)
        ):
            continue
        for text, ranges in zip(texts, ranges_by_text, strict=True):
            _replace_code_spans(text, ranges, soup)


def _replace_code_spans(text: NavigableString, ranges: list[tuple[int, int]], soup: BeautifulSoup) -> None:
    value = str(text)
    nodes: list[PageElement] = []
    end = 0
    for start, stop in ranges:
        content = _code_span_content(value[start:stop])
        # Spans without characters that escaping changes keep the backticks exactly as the author typed them.
        if "*" not in content and "_" not in content and escape_html_tag_starts(content) == content:
            continue
        if start > end:
            nodes.append(NavigableString(value[end:start]))
        code = soup.new_tag("code")
        code.string = content
        nodes.append(code)
        end = stop
    if not nodes:
        return
    if end < len(value):
        nodes.append(NavigableString(value[end:]))
    text.replace_with(*nodes)


def _normalize_admonitions(container: Tag, soup: BeautifulSoup) -> None:
    # Covers Docusaurus, MkDocs / Sphinx, VitePress, MDN, Starlight (<aside>), Zenn (aside.msg), Qiita (div.note.*),
    # and Microsoft Learn (div.alert > .alert-title).
    # Nested admonitions are converted innermost first, so that an outer one never takes an inner one's heading
    # and an inner `<aside>` is not left for the generic `<aside>` removal.
    for admonition in reversed(
        container.select(
            ".theme-admonition, .admonition, .custom-block, .notecard, .starlight-aside, "
            "aside.msg, div.note.info, div.note.warn, div.note.alert, div.alert:has(> .alert-title)"
        )
    ):
        raw_classes = admonition.get("class")
        class_set = {cls for cls in raw_classes if isinstance(cls, str)} if isinstance(raw_classes, list) else set()

        for icon in list(admonition.select(".msg-symbol, span.fa")):
            icon.decompose()

        heading = admonition.select_one(
            '[class*="admonitionHeading" i], .admonition-heading, .admonition-title, .custom-block-title, '
            ".starlight-aside__title, .alert-title"
        )
        if heading is not None:
            heading_text = re.sub(r"\s+", " ", heading.get_text()).strip()
            if heading_text:
                heading.replace_with(_new_bold_paragraph(soup, heading_text))
            else:
                heading.decompose()
        elif ("msg" in class_set or "note" in class_set) and "alert" in class_set:
            admonition.insert(0, _new_bold_paragraph(soup, "Alert"))
        elif "note" in class_set and "warn" in class_set:
            admonition.insert(0, _new_bold_paragraph(soup, "Warning"))

        for content in list(
            admonition.select(
                '[class*="admonitionContent" i], .admonition-content, .starlight-aside__content, .msg-content'
            )
        ):
            content.unwrap()

        admonition.name = "blockquote"


def _new_code_block(soup: BeautifulSoup, language: str, code_text: str) -> Tag:
    pre = soup.new_tag("pre")
    code = soup.new_tag("code", attrs={"data-language": language} if language else None)
    code.string = code_text
    pre.append(code)
    return pre


def _normalize_embeds(container: Tag, soup: BeautifulSoup) -> None:
    # Zenn embeds Mermaid diagrams, HTML/CSS blocks, and link/GitHub cards in `span.zenn-embedded > iframe[data-content]`.
    for embed in list(container.select("span.zenn-embedded")):
        iframe = embed.find("iframe")
        if not isinstance(iframe, Tag):
            continue
        raw_content = iframe.get("data-content")
        if not isinstance(raw_content, str) or not raw_content.strip():
            continue

        decoded = unquote(raw_content).strip()
        if not decoded:
            continue

        raw_classes = embed.get("class")
        class_set = {cls for cls in raw_classes if isinstance(cls, str)} if isinstance(raw_classes, list) else set()

        if "zenn-embedded-mermaid" in class_set:
            embed.replace_with(_new_code_block(soup, "mermaid", decoded))
        elif "zenn-embedded-html" in class_set:
            embed.replace_with(_new_code_block(soup, "html", decoded))
        elif decoded.startswith(("http://", "https://")):
            parent = embed.parent
            has_fallback_link = isinstance(parent, Tag) and any(
                str(anchor.get("href") or "").strip() == decoded for anchor in parent.find_all("a", href=True)
            )
            if has_fallback_link:
                embed.decompose()
            else:
                link = soup.new_tag("a", href=decoded)
                link.string = decoded
                embed.replace_with(link)

    # Qiita renders link cards and Mermaid diagrams as `iframe[data-content]` without fallback anchors in the DOM.
    for iframe in list(container.select("iframe[data-content]")):
        if iframe.parent is None:
            continue
        src = str(iframe.get("src") or "")
        raw_content = iframe.get("data-content")
        if not isinstance(raw_content, str) or not raw_content.strip():
            continue

        if "/embed-contents/mermaid" in src:
            try:
                payload = json.loads(raw_content)
            except json.JSONDecodeError:
                continue
            mermaid_src = payload.get("data") if isinstance(payload, dict) else None
            if isinstance(mermaid_src, str) and mermaid_src.strip():
                iframe.replace_with(_new_code_block(soup, "mermaid", mermaid_src.strip()))
        elif "/embed-contents/link-card" in src:
            decoded = unquote(raw_content).strip()
            if decoded.startswith(("http://", "https://")):
                link = soup.new_tag("a", href=decoded)
                link.string = decoded
                iframe.replace_with(link)

    # note wraps embeds in `figure[embedded-service]`. Link cards hold a titled anchor; note article cards, YouTube,
    # and other iframes stay empty until they scroll into view, so they fall back to the embedded URL. Embeds that
    # rendered their own text (such as tweet blockquotes) are kept as they are.
    for figure in list(container.select("figure[embedded-service]")):
        caption = figure.find("figcaption")
        card_link = figure.select_one(".external-article-widget a[href]")
        if card_link is not None:
            url = str(card_link.get("href") or "").strip()
            title_el = card_link.select_one(".external-article-widget-title")
            label = re.sub(r"\s+", " ", title_el.get_text()).strip() if title_el is not None else ""
        elif _shows_text_or_image([child for child in figure.children if child is not caption]):
            continue
        else:
            url = _note_embed_url(figure)
            label = ""
        if not url.startswith(("http://", "https://")):
            continue

        paragraph = soup.new_tag("p")
        link = soup.new_tag("a", href=url)
        link.string = label or url
        paragraph.append(link)
        figure.clear()
        figure.append(paragraph)
        if caption is not None:
            figure.append(caption)


def _shows_text_or_image(nodes: list[PageElement]) -> bool:
    for node in nodes:
        if isinstance(node, Tag):
            if node.name == "img" or node.find("img") is not None or not _is_blank(node.get_text()):
                return True
        elif isinstance(node, NavigableString) and not isinstance(node, Comment) and not _is_blank(str(node)):
            return True
    return False


def _note_embed_url(figure: Tag) -> str:
    candidates: list[object] = [figure.get("data-src")]
    if (anchor := figure.find("a", href=True)) is not None:
        candidates.append(anchor.get("href"))
    if (iframe := figure.find("iframe")) is not None:
        candidates.extend((iframe.get("src"), iframe.get("data-src")))
    # note writes the string "null" into `data-src` when the embed has no source URL.
    return next(
        (
            url
            for value in candidates
            if isinstance(value, str) and (url := value.strip()).startswith(("http://", "https://"))
        ),
        "",
    )


def _normalize_math(container: Tag, soup: BeautifulSoup) -> None:
    # KaTeX renders both MathML (containing an `application/x-tex` annotation) and an aria-hidden visual DOM tree.
    # Replace each math container with a marker `<math>` tag so `_DomMarkdownConverter.convert_math` emits raw TeX.
    for selector in ("embed-katex", ".katex-display", ".katex"):
        for el in list(container.select(selector)):
            if el.parent is None or el.find_parent("pre") is not None:
                continue

            tex = ""
            annotation = el.select_one('annotation[encoding="application/x-tex"]')
            if annotation is not None:
                tex = annotation.get_text().strip()
            if not tex:
                raw_source = el.get("data-tex-source")
                if isinstance(raw_source, str):
                    tex = raw_source.strip()
            if not tex and el.name == "embed-katex" and el.select_one(".katex") is None:
                # Before client-side hydration, Zenn's `<embed-katex>` stores raw TeX directly or inside `<eq>`.
                tex = el.get_text().strip()
            if not tex:
                continue

            raw_classes = el.get("class")
            class_set = {cls for cls in raw_classes if isinstance(cls, str)} if isinstance(raw_classes, list) else set()
            math_tag = el.find("math")
            is_display = (
                "katex-display" in class_set
                or el.select_one(".katex-display") is not None
                or (isinstance(math_tag, Tag) and str(math_tag.get("display") or "").lower() == "block")
                or (
                    el.name == "embed-katex"
                    and el.has_attr("display-mode")
                    and str(el.get("display-mode")).lower() not in ("0", "false")
                )
            )
            marker = soup.new_tag(
                "math",
                attrs={
                    "data-crwl2md-tex": tex,
                    "data-crwl2md-display": "block" if is_display else "inline",
                },
            )
            el.replace_with(marker)


def _first_srcset_url(srcset: str) -> str:
    # Per the HTML srcset grammar, a URL runs up to whitespace, so commas inside it (Cloudinary `w_100,h_100`)
    # do not split candidates; leading separators and commas trailing a descriptor-less URL are skipped.
    match = _SRCSET_FIRST_URL_RE.match(srcset)
    return match.group(1).rstrip(",") if match else ""


def _pick_image_src(el: Tag) -> str:
    srcset = el.get("srcset") or el.get("data-srcset")
    first_srcset_url = _first_srcset_url(srcset) if isinstance(srcset, str) else None
    candidates = [
        value.strip()
        for value in (el.get("src"), el.get("data-src"), el.get("data-lazy-src"), first_srcset_url)
        if isinstance(value, str) and value.strip()
    ]
    # Lazy-loading scripts park a `data:` placeholder in `src` and keep the real URL in another attribute.
    return next((src for src in candidates if not src.startswith("data:")), candidates[0] if candidates else "")


def _code_text(node: PageElement) -> str:
    # Rebuild <pre> text the way a browser lays it out: <br> and block-level line wrappers
    # (Docusaurus `div.token-line`, Expressive Code `div.ec-line`) each end a line exactly once.
    if isinstance(node, Comment):
        return ""
    if isinstance(node, NavigableString):
        return str(node)
    if not isinstance(node, Tag):
        return ""
    if node.name == "br":
        return "\n"
    text = "".join(_code_text(child) for child in node.children)
    if node.name in _CODE_LINE_WRAPPER_TAGS and text and not text.endswith("\n"):
        text += "\n"
    return text


def _inline_code(text: str) -> str:
    longest = max((len(match.group(0)) for match in _BACKTICK_RUN_RE.finditer(text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"


class _DomMarkdownConverter(MarkdownConverter):
    def __init__(self, *, base_url: str = "", **options: Any) -> None:
        super().__init__(**options)
        self._base_url = base_url if base_url.startswith(("http://", "https://")) else ""

    def escape(self, text: str, parent_tags: set[str]) -> str:
        # Text such as `&lt;script&gt;` must stay literal instead of turning into raw HTML in the Markdown.
        return escape_html_tag_starts(str(cast(Any, super()).escape(text, parent_tags)))

    def convert_a(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        # Anchors wrapping block children (such as avatar/topic cards) emit newlines that break inline Markdown links.
        if "_noformat" not in parent_tags and ("\n" in text or "\r" in text):
            text = re.sub(r"[ \t]*\r?\n[ \t\r\n]*", " ", text.strip("\r\n"))
        return str(cast(Any, super()).convert_a(el, text, parent_tags))

    def convert_input(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        if "li" in parent_tags and str(el.get("type") or "").lower() == "checkbox":
            return "[x] " if el.has_attr("checked") else "[ ] "
        return ""

    def convert_li(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        stripped = text.lstrip(" \t\r\n")
        if stripped.startswith(("[ ] ", "[x] ")):
            text = _TASK_CHECKBOX_GAP_RE.sub(r"\1 ", stripped, count=1)
        # A line holding only a tag starts a CommonMark HTML block, which runs on to the next blank line and would turn
        # a nested list right below an image into raw text.
        text = _LONE_IMG_FIRST_LINE_RE.sub(r"\1\n\n", text.lstrip(" \t\r\n"), count=1)
        return str(cast(Any, super()).convert_li(el, text, parent_tags))

    def convert_blockquote(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        result = str(cast(Any, super()).convert_blockquote(el, text, parent_tags))
        # markdownify emits a single leading newline for blockquotes, which leaves a preceding bare `<img>`
        # (a CommonMark type-7 HTML block) without the blank line needed to end the HTML block before `>`.
        if (
            "_inline" not in parent_tags
            and result.startswith("\n")
            and not result.startswith("\n\n")
            and result.strip()
        ):
            return "\n" + result
        return result

    def convert_math(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        if el.has_attr("data-crwl2md-tex"):
            tex = str(el["data-crwl2md-tex"]).strip()
            if not tex:
                return ""
            if el.get("data-crwl2md-display") == "block" and "td" not in parent_tags and "th" not in parent_tags:
                return f"\n\n$$\n{tex}\n$$\n\n"
            single_line = re.sub(r"\s*\r?\n\s*", " ", tex)
            return f"${single_line}$"
        return text

    def convert_summary(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        if "details" not in parent_tags:
            return text
        # Raw HTML inside a `<summary>` block is not parsed as Markdown, so avoid markdownify backslash escapes.
        summary_text = html_lib.escape(re.sub(r"\s+", " ", el.get_text()).strip(), quote=False)
        return f"<summary>{summary_text}</summary>\n\n" if summary_text else ""

    def convert_details(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        body = text.strip()
        if not body:
            return ""
        open_attr = " open" if el.has_attr("open") else ""
        # Keep a blank line before Markdown body when no `<summary>` opens the block, and before `</details>`.
        lead_sep = "\n" if body.startswith("<summary>") else "\n\n"
        return f"\n\n<details{open_attr}>{lead_sep}{body}\n\n</details>\n\n"

    def convert_pre(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        code = _PRE_LEADING_BLANK_RE.sub("", _code_text(el)).rstrip(" \n")
        if not code:
            return ""
        if "td" in parent_tags or "th" in parent_tags:
            # Fenced code blocks break Markdown table rows, so render lines as inline code separated by <br>.
            return "<br>".join(_inline_code(line) if line else "" for line in code.split("\n"))
        # Code that itself contains ``` needs a longer fence, otherwise the block would end early.
        longest_run = max((len(run) for run in _BACKTICK_FENCE_RUN_RE.findall(code)), default=2)
        fence = "`" * (longest_run + 1)
        return f"\n\n{fence}{_detect_code_language(el)}\n{code}\n{fence}\n\n"

    def _convert_table_cell(self, el: Tag, text: str) -> str:
        colspan = 1
        raw_colspan = el.get("colspan")
        if isinstance(raw_colspan, str) and raw_colspan.isdigit():
            colspan = max(1, min(1000, int(raw_colspan)))
        cell_text = _UNESCAPED_PIPE_RE.sub(r"\|", text.strip().replace("\n", " "))
        return f" {cell_text}" + " |" * colspan

    def convert_td(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        return self._convert_table_cell(el, text)

    def convert_th(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        return self._convert_table_cell(el, text)

    def convert_img(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        src = _pick_image_src(el)
        if not src:
            return ""
        if self._base_url and not src.startswith(("http://", "https://", "data:")):
            src = urljoin(self._base_url, src)

        attrs: list[str] = [f'src="{html_lib.escape(src, quote=True)}"']
        for attr_name in ("alt", "title", "width", "height"):
            raw_val = el.get(attr_name)
            if isinstance(raw_val, str):
                val = raw_val.strip()
                if val or attr_name == "alt":
                    attrs.append(f'{attr_name}="{html_lib.escape(val, quote=True)}"')
        return f"<img {' '.join(attrs)}>"


def _postprocess_markdown(markdown: str) -> str:
    text = markdown.replace("\r\n", "\n").replace("\r", "\n").replace("\u200b", "")

    # Whitespace cleanup applies to prose only; code blocks must come through unchanged.
    lines: list[str] = []
    for line, in_code_block in iter_lines_with_code_flag(text):
        if not in_code_block:
            line = line.rstrip()
            if not line and lines and not lines[-1]:
                continue
        lines.append(line)
    return "\n".join(lines).strip()


def _resolve_base_url(soup: BeautifulSoup, page_url: str) -> str:
    # HTML honors the first <base> element that carries an href attribute.
    base_tag = soup.find("base", href=True)
    if isinstance(base_tag, Tag):
        raw_href = base_tag.get("href")
        if isinstance(raw_href, str) and (href := raw_href.strip()):
            resolved = urljoin(page_url, href) if page_url else href
            if resolved.startswith(("http://", "https://")):
                return resolved
    return page_url


def extract_base_url(html: str, page_url: str = "") -> str:
    """Return the effective base URL for resolving relative links, honoring HTML `<base href>`."""
    if not html.strip():
        return page_url
    return _resolve_base_url(BeautifulSoup(html, "lxml"), page_url)


def _match_main_container(soup: BeautifulSoup, *, include_shadow: bool) -> Tag | None:
    for rule in MAIN_CONTAINER_RULES:
        matches = [
            el
            for el in soup.select(rule.selector)
            if (include_shadow or not el.has_attr(SHADOW_DOM_ATTR)) and not _is_inside_non_content_widget(el)
        ]
        if len(matches) == 1 or (len(matches) > 1 and not rule.unique):
            return matches[0]
    return None


def _select_main_container(soup: BeautifulSoup) -> Tag:
    # Prefer light-DOM landmarks first (matching browser `querySelectorAll` semantics) so that floating
    # Web Components whose flattened Shadow DOM contains `<main>` or `<article>` never override the page body.
    # Fall back to Shadow DOM containers only when the page itself is rendered inside a Web Component.
    if (target := _match_main_container(soup, include_shadow=False)) is not None:
        return target
    if (target := _match_main_container(soup, include_shadow=True)) is not None:
        return target
    body = soup.select_one("body")
    return body if body is not None else soup


def _clean_heading_text(heading: Tag) -> str:
    clone = copy.copy(heading)
    for icon in clone.select(", ".join(_ICON_FONT_SELECTORS)):
        icon.decompose()
    for anchor in list(clone.find_all("a")):
        if _HEADING_ANCHOR_TEXT_RE.match(anchor.get_text()):
            anchor.decompose()
    return re.sub(r"\s+", " ", clone.get_text()).strip()


def _find_enclosing_article_h1(target: Tag) -> Tag | None:
    if target.name in ("main", "article", "body") or target.get("role") == "main":
        return None
    article = target.find_parent("article")
    if article is None:
        return None
    for h1 in article.find_all("h1"):
        if h1 is target or target in h1.parents:
            continue
        if h1.find_parent(["nav", "aside"]) is not None or h1.find_parent(id="discuss") is not None:
            continue
        if _clean_heading_text(h1):
            return h1
    return None


def _prepend_enclosing_article_h1(target: Tag) -> None:
    # Body-only containers (Qiita `.it-MdContent`, Zenn `.znc`) sit below the article's title `<h1>` inside `<article>`.
    external_h1 = _find_enclosing_article_h1(target)
    if external_h1 is None:
        return
    external_text = _clean_heading_text(external_h1)
    first_h1 = target.find("h1")
    if isinstance(first_h1, Tag) and _clean_heading_text(first_h1) == external_text:
        return
    target.insert(0, copy.copy(external_h1))


def extract_markdown(html: str, url: str = "") -> str:
    """Convert the main content of an HTML page into cleaned Markdown, resolving image URLs against `url`."""
    if not html.strip():
        return ""

    soup = BeautifulSoup(html, "lxml")
    effective_url = _resolve_base_url(soup, url)
    target = _select_main_container(soup)
    _prepend_enclosing_article_h1(target)

    # Strip ligature icon fonts first so tab labels and admonition headings do not inherit glyph names.
    for icon in target.select(", ".join(_ICON_FONT_SELECTORS)):
        icon.decompose()

    # Tab labels and <aside> callouts must be rewritten before the generic <button>/<aside> removal.
    _label_tab_panels(target, soup)
    _normalize_admonitions(target, soup)
    _normalize_math(target, soup)
    _normalize_embeds(target, soup)
    _strip_unwanted_dom_elements(target)
    _convert_typed_code_spans(target, soup)
    _unwrap_self_linked_images(target, effective_url)
    _strip_redundant_line_breaks(target)
    _tighten_list_items(target)

    converter = _DomMarkdownConverter(
        base_url=effective_url,
        heading_style="ATX",
        bullets="-",
        # Trailing-space line breaks would be lost to whitespace cleanup, so <br> becomes a backslash break.
        newline_style="BACKSLASH",
        # Disable <href> shortcut links so relative URLs are not misparsed as HTML tags and remain rewritable.
        autolinks=False,
        sub_symbol="<sub>",
        sup_symbol="<sup>",
    )
    # Convert the parsed tree directly instead of re-parsing `str(target)`. Detaching keeps code language detection,
    # which looks at ancestors, inside the container, and smoothing merges the adjacent strings left by DOM edits.
    if target.parent is not None:
        target.extract()
    target.smooth()
    return _postprocess_markdown(converter.convert_soup(target))


def _to_plain_text(inline_markdown: str) -> str:
    text = _HTML_IMG_TAG_RE.sub(r"\1", inline_markdown)
    text = _SUB_SUP_TAG_RE.sub(r"\1", text)
    text = _MD_LINK_RE.sub(r"\1", text)
    # Inline code keeps its content, such as `**` or `__init__`, which formatting removal would otherwise strip.
    pieces: list[str] = []
    end = 0
    for start, stop in code_span_ranges(text) if "`" in text else ():
        pieces.extend((_strip_inline_formatting(text[end:start]), _code_span_content(text[start:stop])))
        end = stop
    pieces.append(_strip_inline_formatting(text[end:]))
    return re.sub(r"\s+", " ", "".join(pieces)).strip()


def _strip_inline_formatting(text: str) -> str:
    return _MD_ESCAPE_RE.sub(r"\1", _MD_FORMAT_RE.sub("", text))


def _extract_first_h1_from_markdown(markdown: str) -> str:
    for line, in_code_block in iter_lines_with_code_flag(markdown):
        stripped = line.strip()
        if not in_code_block and stripped.startswith("# "):
            return _to_plain_text(stripped[2:])
    return ""


def _is_paragraph_line(stripped: str) -> bool:
    return not (
        not stripped
        or stripped.startswith(("- ", "* ", "+ ", ">", "|", "![", "<img", "<details", "<summary", "</details", "$$"))
        or _ATX_HEADING_RE.match(stripped)
        or _THEMATIC_BREAK_RE.match(stripped)
        or _ORDERED_LIST_ITEM_RE.match(stripped)
    )


def _has_alphanumeric(text: str) -> bool:
    return any(unicodedata.category(ch)[0] in ("L", "N") for ch in text)


def _extract_first_paragraph(markdown: str) -> str:
    paragraph_lines: list[str] = []
    for line, in_code_block in iter_lines_with_code_flag(markdown):
        stripped = line.strip()
        if not in_code_block and _is_paragraph_line(stripped):
            if not paragraph_lines and not _has_alphanumeric(_to_plain_text(stripped)):
                continue
            paragraph_lines.append(stripped)
        elif paragraph_lines:
            break
    return _to_plain_text(" ".join(paragraph_lines))


def _truncate_text(text: str, max_length: int = 150) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= max_length:
        return clean
    return clean[: max_length - 3].rstrip() + "..."


def extract_first_paragraph_description(markdown: str) -> str:
    """Extract and truncate the first prose paragraph of `markdown` for use as a page description."""
    if first_para := _extract_first_paragraph(markdown):
        return _truncate_text(first_para)
    return ""


def extract_page_metadata(html: str, markdown: str, fallback_title: str = "") -> PageMetadata:
    """Extract page title and description from HTML metadata and rendered Markdown."""
    soup = BeautifulSoup(html, "lxml") if html.strip() else BeautifulSoup("", "lxml")

    title = _extract_first_h1_from_markdown(markdown)
    # Look for <h1> in the content area only; a site-name <h1> in the page header would title every page alike.
    if not title:
        main_container = _select_main_container(soup)
        h1 = _find_enclosing_article_h1(main_container) or main_container.find("h1")
        if isinstance(h1, Tag):
            title = _clean_heading_text(h1)

    if not title:
        og_title = soup.select_one('meta[property="og:title"]')
        if og_title is not None and isinstance(og_title.get("content"), str):
            title = str(og_title["content"]).strip()

    if not title and soup.title is not None:
        raw_title = re.sub(r"\s+", " ", soup.title.get_text()).strip()
        for sep in (" | ", " - ", " — ", " · "):
            if sep in raw_title and (prefix := raw_title.split(sep, 1)[0].strip()):
                raw_title = prefix
                break
        title = raw_title

    if not title:
        title = fallback_title.strip() or "Untitled"

    description = ""
    description_from_meta = False
    for meta_selector in ('meta[name="description"]', 'meta[property="og:description"]'):
        meta = soup.select_one(meta_selector)
        if meta is not None and isinstance(meta.get("content"), str) and (candidate := str(meta["content"]).strip()):
            description = _truncate_text(candidate)
            description_from_meta = True
            break

    if not description:
        description = extract_first_paragraph_description(markdown)

    return PageMetadata(title=title, description=description or title, description_from_meta=description_from_meta)


def _tag_classes_str(tag: Tag) -> str:
    raw_classes = tag.get("class")
    if isinstance(raw_classes, list):
        return " ".join(str(c) for c in raw_classes)
    return str(raw_classes or "")


def _is_active_leaf_nav_item(li: Tag) -> bool:
    if li.find(["ul", "ol", "button", "input", "select"]) is not None or li.find("a", href=True) is not None:
        return False
    for node in (li, *li.find_all(True)):
        if str(node.get("aria-current") or "").lower() == "page":
            return True
        if _ACTIVE_NAV_CLASS_RE.search(_tag_classes_str(node)):
            return True
    return False


def _is_active_nav_anchor(anchor: Tag) -> bool:
    if (
        str(anchor.get("aria-current") or "").lower() == "page"
        or _ACTIVE_NAV_CLASS_RE.search(_tag_classes_str(anchor)) is not None
    ):
        return True
    parent = anchor.parent
    return (
        isinstance(parent, Tag)
        and parent.name == "li"
        and parent.find(["ul", "ol"]) is None
        and (
            str(parent.get("aria-current") or "").lower() == "page"
            or _ACTIVE_NAV_CLASS_RE.search(_tag_classes_str(parent)) is not None
        )
    )


def _collect_sidebar_links(
    soup: BeautifulSoup,
    effective_base: str,
    base_host: str,
    clean_base_url: str,
    *,
    include_shadow: bool,
) -> list[str]:
    candidate_links: list[str] = []
    seen: set[str] = set()

    for selector in _SIDEBAR_SELECTORS:
        for container in soup.select(selector):
            if (not include_shadow and container.has_attr(SHADOW_DOM_ATTR)) or _is_inside_non_content_widget(container):
                continue
            aria_label = str(container.get("aria-label") or "").lower()
            classes = _tag_classes_str(container).lower()
            if "breadcrumb" in aria_label or "pagination" in classes or "table-of-contents" in classes:
                continue

            container_entries: list[tuple[bool, str]] = []
            anchor_keys: set[str] = set()
            for node in container.find_all(["a", "li"]):
                if _is_inside_non_content_widget(node):
                    continue
                if node.name == "li":
                    # Themes such as mkdocs-terminal render the active page in the sidebar as `<span class="...--active">`
                    # without an `<a>` tag; record `base_url` at that slot so it keeps its sidebar position in `index.md`.
                    if clean_base_url and _is_active_leaf_nav_item(node):
                        container_entries.append((False, clean_base_url))
                    continue

                if not node.has_attr("href"):
                    continue
                href = str(node["href"]).strip()
                if href == "#":
                    # Sphinx themes render the active page in the sidebar as `<a class="reference internal current" href="#">`.
                    if clean_base_url and _is_active_nav_anchor(node):
                        container_entries.append((False, clean_base_url))
                    continue
                if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                    continue

                abs_url = urljoin(effective_base, href) if effective_base else href
                parsed = urlparse(abs_url)
                if parsed.scheme and parsed.scheme not in ("http", "https"):
                    continue
                if base_host and parsed.netloc and url_host(canonicalize_url(abs_url)) != base_host:
                    continue

                clean_url = parsed._replace(fragment="").geturl()
                anchor_keys.add(canonicalize_url(clean_url))
                container_entries.append((True, clean_url))

            # Ignore nav containers with no real document links (e.g. a linkless toolbar with an active badge).
            if not anchor_keys:
                continue

            for is_anchor, clean_url in container_entries:
                key = canonicalize_url(clean_url)
                if not is_anchor and key in anchor_keys:
                    continue
                if key not in seen:
                    seen.add(key)
                    candidate_links.append(clean_url)

        if candidate_links:
            break

    return candidate_links


def extract_sidebar_links(html: str, base_url: str) -> list[str]:
    """Extract ordered, same-host document URLs from sidebar navigation DOM."""
    if not html.strip():
        return []

    soup = BeautifulSoup(html, "lxml")
    effective_base = _resolve_base_url(soup, base_url)
    # Hosts and duplicates are compared by canonical URL, as the sidebar may spell a URL differently from `base_url`
    # (raw non-ASCII characters against Chromium's percent-encoding, an IDN against Punycode, or a default port).
    base_host = url_host(canonicalize_url(base_url)) if base_url else ""
    clean_base_url = (
        urlparse(base_url)._replace(fragment="").geturl() if base_url.startswith(("http://", "https://")) else ""
    )

    if links := _collect_sidebar_links(soup, effective_base, base_host, clean_base_url, include_shadow=False):
        return links
    return _collect_sidebar_links(soup, effective_base, base_host, clean_base_url, include_shadow=True)
