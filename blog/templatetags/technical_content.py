import re
from functools import lru_cache

import nh3
from bs4 import BeautifulSoup
from django import template
from django.utils.text import slugify
from django.utils.safestring import mark_safe

register = template.Library()

CODE_LANGUAGES = {
    "apache",
    "bash",
    "c",
    "clojure",
    "cmake",
    "cpp",
    "csharp",
    "css",
    "dart",
    "diff",
    "dockerfile",
    "fortran",
    "fsharp",
    "go",
    "graphql",
    "gradle",
    "groovy",
    "haskell",
    "hcl",
    "html",
    "http",
    "ini",
    "java",
    "javascript",
    "julia",
    "json",
    "kotlin",
    "less",
    "lua",
    "makefile",
    "markdown",
    "matlab",
    "mermaid",
    "nginx",
    "objectivec",
    "ocaml",
    "perl",
    "php",
    "powershell",
    "python",
    "protobuf",
    "prolog",
    "r",
    "ruby",
    "rust",
    "scala",
    "scheme",
    "scss",
    "shell",
    "smalltalk",
    "sml",
    "sql",
    "swift",
    "tcl",
    "tex",
    "toml",
    "typescript",
    "vbnet",
    "verilog",
    "vhdl",
    "vim",
    "x86asm",
    "xml",
    "yaml",
}
CODE_CLASSES = {f"language-{language}" for language in CODE_LANGUAGES}
CALLOUT_CLASSES = {"callout", "callout-info", "callout-warning", "callout-note"}

ALLOWED_TAGS = {
    "a",
    "aside",
    "blockquote",
    "br",
    "caption",
    "code",
    "dd",
    "del",
    "div",
    "dl",
    "dt",
    "em",
    "figcaption",
    "figure",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "img",
    "ins",
    "li",
    "ol",
    "p",
    "pre",
    "section",
    "span",
    "strong",
    "sub",
    "sup",
    "table",
    "tbody",
    "td",
    "tfoot",
    "th",
    "thead",
    "tr",
    "u",
    "ul",
}

ALLOWED_ATTRIBUTES = {
    "*": {"id", "role", "title", "aria-label", "aria-describedby"},
    "a": {"href"},
    "img": {"src", "alt", "width", "height"},
    "li": {"value"},
    "ol": {"start"},
    "td": {"colspan", "rowspan", "headers"},
    "th": {"colspan", "rowspan", "headers", "scope"},
}

ALLOWED_CLASSES = {
    "aside": CALLOUT_CLASSES,
    "code": CODE_CLASSES,
    "div": CALLOUT_CLASSES | {"footnotes"},
    "figure": {"diagram"},
    "pre": CODE_CLASSES | {"mermaid"},
    "section": {"footnotes"},
    "span": {"math", "math-inline", "math-display"},
}


@lru_cache(maxsize=1)
def article_html_cleaner():
    return nh3.Cleaner(
        tags=ALLOWED_TAGS,
        clean_content_tags={"iframe", "object", "script", "style", "template"},
        attributes=ALLOWED_ATTRIBUTES,
        allowed_classes=ALLOWED_CLASSES,
        url_schemes={"http", "https", "mailto"},
        url_relative="pass_through",
        link_rel="noopener noreferrer",
        strip_comments=True,
    )


@register.filter(name="technical_content")
def technical_content(value):
    """Return article HTML sanitized to the publishing allowlist."""
    if value is None:
        return ""
    return mark_safe(article_html_cleaner().clean(str(value)))


_DISPLAY_MATH_RE = re.compile(
    r"(?s)(?:\\\[.*?\\\]|\\\(.*?\\\)|\\begin\{(equation\*?|align\*?|gather\*?)\}.*?\\end\{\1\}|\$\$.*?\$\$)"
)
_INLINE_MATH_RE = re.compile(r"(?<!\\)\$(?!\s).*?(?<!\\)\$")
_MATH_SOURCE_RE = re.compile(
    r"\\(?:\(|\[|begin\{(?:equation\*?|align\*?|gather\*?)\})|\$\$"
)


@register.filter(name="article_excerpt")
def article_excerpt(value, word_limit=40):
    """Create a plain-text archive excerpt without cutting technical markup."""
    if value is None:
        return ""

    soup = BeautifulSoup(article_html_cleaner().clean(str(value)), "html.parser")
    for element in soup.select("pre, table, figure, script, style, .footnotes"):
        element.decompose()

    excerpt = soup.get_text(" ", strip=True)
    excerpt = _DISPLAY_MATH_RE.sub(" ", excerpt)
    excerpt = _INLINE_MATH_RE.sub(" ", excerpt)
    excerpt = re.sub(r"\s+", " ", excerpt).strip()
    words = excerpt.split()
    try:
        limit = max(1, int(word_limit))
    except (TypeError, ValueError):
        limit = 40
    if len(words) > limit:
        excerpt = " ".join(words[:limit]) + "…"
    return excerpt


def prepare_article_content(value, reserved_ids=()):
    """Sanitize article HTML and add stable anchors for its section headings."""
    cleaned = article_html_cleaner().clean(str(value or ""))
    soup = BeautifulSoup(cleaned, "html.parser")

    # Summernote can save a whole math-bearing paragraph inside an inline code
    # element when the code style is active during entry. Keep genuine inline
    # code and fenced code intact, but restore prose paragraphs so MathJax can
    # process their expressions and the article typography remains readable.
    for code in soup.find_all("code"):
        if code.find_parent("pre") is not None or code.parent is None:
            continue
        if code.parent.name != "p":
            continue
        text = code.get_text(" ", strip=True)
        if len(text.split()) >= 8 and _MATH_SOURCE_RE.search(text):
            code.unwrap()

    heading_names = {"h2", "h3", "h4", "h5", "h6"}
    used_ids = set(reserved_ids) | {
        tag.get("id")
        for tag in soup.find_all(attrs={"id": True})
        if tag.name not in heading_names
    }
    toc = []

    for heading in soup.find_all(heading_names):
        title = heading.get_text(" ", strip=True)
        existing_id = heading.get("id", "")
        base_id = (
            existing_id
            if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]*", existing_id)
            else slugify(title)
        ) or f"section-{len(toc) + 1}"
        section_id = base_id
        suffix = 2
        while section_id in used_ids:
            section_id = f"{base_id}-{suffix}"
            suffix += 1

        heading["id"] = section_id
        used_ids.add(section_id)
        if title:
            toc.append(
                {
                    "id": section_id,
                    "title": title,
                    "level": int(heading.name[1]),
                }
            )

    return mark_safe(str(soup)), toc
