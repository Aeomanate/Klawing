"""Contract tests for Markdown source parsing and semantic HTML preservation."""
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from markdown_source import load_source, main_content, render_markdown


def test_render_markdown_preserves_inline_and_block_mathml() -> None:
    source = """# Heading

Inline <math><mi>x</mi></math> stays inline.

<math display="block"><mrow><mi>x</mi></mrow></math>
"""
    rendered = render_markdown(source)

    inline = rendered.find("math", attrs={"display": None})
    block = rendered.find("math", attrs={"display": "block"})

    assert inline is not None
    assert inline.find("mi").get_text() == "x"
    assert block is not None
    assert block.parent.name == "p"
    assert "math-equation" in block.parent.get("class", [])


def test_front_matter_is_removed_without_dropping_document_body() -> None:
    rendered = render_markdown("""---
title: Example
language: en
---

# Actual content
""")

    assert rendered.find("h1").get_text() == "Actual content"
    assert rendered.find("title") is None


def test_project_relative_resource_paths_are_normalized() -> None:
    rendered = render_markdown('![diagram](../res/diagram.png)')

    assert rendered.find("img")["src"] == "res/diagram.png"


def test_main_content_prefers_explicit_document_main() -> None:
    soup = BeautifulSoup(
        "<html><body><header>Shell</header><main id='doc-content'>Body</main></body></html>",
        "html.parser",
    )

    assert main_content(soup).get_text(strip=True) == "Body"


def test_load_source_rejects_unsupported_extensions(tmp_path: Path) -> None:
    source = tmp_path / "document.txt"
    source.write_text("plain text", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported document source format"):
        load_source(source)
