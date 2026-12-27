from functools import lru_cache

import nh3
from django import template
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
