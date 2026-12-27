import html
import re
from pathlib import Path
from uuid import uuid4

import markdown
from bs4 import BeautifulSoup
from django import forms
from django.utils.html import strip_tags

from .models import Post

MATH_DELIMITERS = re.compile(
    r"\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)|\$\$[\s\S]*?\$\$|(?<!\\)\$(?!\$)(?:\\.|[^$\n])*?(?<!\\)\$"
)


def markdown_to_article_html(source, article_title=""):
    placeholders = {}
    prefix = f"LLKMATH{uuid4().hex.upper()}TOKEN"

    def mask_formula(match):
        token = f"{prefix}{len(placeholders)}END"
        placeholders[token] = html.escape(match.group(0), quote=False)
        return token

    masked_source = MATH_DELIMITERS.sub(mask_formula, source)
    result = markdown.markdown(
        masked_source,
        extensions=["extra", "sane_lists"],
        output_format="html",
    )
    for token, formula in placeholders.items():
        result = result.replace(token, formula)

    soup = BeautifulSoup(result, "html.parser")
    first_h1 = soup.find("h1")
    if first_h1:
        if first_h1.get_text(" ", strip=True).casefold() == article_title.strip().casefold():
            first_h1.decompose()
            for heading in soup.find_all("h1"):
                heading.name = "h2"
        else:
            for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5"]):
                heading.name = f"h{int(heading.name[1]) + 1}"
    return str(soup)


class PostAdminForm(forms.ModelForm):
    markdown_file = forms.FileField(
        required=False,
        label="Import Markdown file",
        help_text=(
            "Optional .md or .markdown file. Its contents replace the article body "
            "when you save; Markdown HTML is sanitized by the public rendering pipeline."
        ),
    )
    confirm_markdown_replace = forms.BooleanField(
        required=False,
        label="Replace the current body with the imported Markdown file",
    )

    class Meta:
        model = Post
        fields = "__all__"

    def clean_markdown_file(self):
        upload = self.cleaned_data.get("markdown_file")
        if upload is None:
            return None

        if Path(upload.name).suffix.lower() not in {".md", ".markdown"}:
            raise forms.ValidationError("Choose a Markdown file with a .md or .markdown extension.")
        if upload.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Markdown files must be 2 MB or smaller.")

        try:
            source = upload.read().decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise forms.ValidationError("Markdown files must use UTF-8 encoding.") from error

        self.cleaned_data["_markdown_source"] = source
        return upload

    def clean(self):
        cleaned_data = super().clean()
        markdown_source = cleaned_data.get("_markdown_source")
        if markdown_source is None:
            return cleaned_data

        current_body = cleaned_data.get("body") or ""
        if strip_tags(current_body).strip() and not cleaned_data.get("confirm_markdown_replace"):
            self.add_error(
                "confirm_markdown_replace",
                "Confirm replacement so the current editor content is not overwritten accidentally.",
            )
            return cleaned_data

        cleaned_data["body"] = markdown_to_article_html(
            markdown_source,
            article_title=cleaned_data.get("title", ""),
        )
        return cleaned_data
