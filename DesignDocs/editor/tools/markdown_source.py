#!/usr/bin/env python3
"""Markdown source loading and semantic MathML handling for DesignDocs."""
from __future__ import annotations

import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag
from markdown_it import MarkdownIt

_MD = MarkdownIt('commonmark', {'html': True, 'breaks': False, 'linkify': False}).enable('table')


def render_markdown(source_text: str) -> BeautifulSoup:
    """Render Markdown while keeping MathML opaque to Markdown emphasis parsing."""
    text = source_text.lstrip('\ufeff')
    if text.startswith('---\n'):
        end = text.find('\n---\n', 4)
        if end >= 0:
            text = text[end + 5:]

    math_map: dict[str, str] = {}
    def protect_math(match: re.Match) -> str:
        token = f'DDMATHOPAQUE{len(math_map):06d}END'
        math_map[token] = match.group(0)
        return token
    text = re.sub(r'<math\b.*?</math>', protect_math, text, flags=re.S)

    soup = BeautifulSoup(_MD.render(text), 'html.parser')
    if math_map:
        token_pattern = re.compile('(' + '|'.join(re.escape(token) for token in math_map) + ')')
        for text_node in list(soup.find_all(string=True)):
            value = str(text_node)
            if not any(token in value for token in math_map):
                continue
            for part in token_pattern.split(value):
                if not part:
                    continue
                if part in math_map:
                    fragment = BeautifulSoup(math_map[part], 'html.parser')
                    nodes = list(fragment.contents)
                else:
                    nodes = [NavigableString(part)]
                for node in nodes:
                    text_node.insert_before(node)
            text_node.extract()

    # Block MathML receives its visual wrapper at build time; the Markdown source stays semantic.
    for math in list(soup.find_all('math')):
        if math.get('display') != 'block' or math.find_parent(['td', 'th']):
            continue
        parent = math.parent
        if isinstance(parent, Tag) and parent.name == 'p':
            paragraph = parent
            paragraph['class'] = list(dict.fromkeys((paragraph.get('class') or []) + ['math-equation']))
        else:
            paragraph = soup.new_tag('p', attrs={'class': 'math-equation'})
            math.wrap(paragraph)
        for attribute in ('data-anchor-id', 'data-anchor-type'):
            if math.has_attr(attribute):
                paragraph[attribute] = math[attribute]
                del math[attribute]

    for image in soup.select('img[src^="../res/"]'):
        image['src'] = image['src'][3:]
    return soup


def load_source(path: Path) -> BeautifulSoup:
    suffix = path.suffix.lower()
    if suffix == '.md':
        return render_markdown(path.read_text(encoding='utf-8'))
    if suffix in {'.html', '.htm'}:
        return BeautifulSoup(path.read_text(encoding='utf-8'), 'html.parser')
    raise ValueError(f'Unsupported document source format: {path.suffix}')


def main_content(soup: BeautifulSoup) -> Tag:
    main = soup.select_one('main#doc-content') or soup.body
    if main is None:
        return soup
    return main


