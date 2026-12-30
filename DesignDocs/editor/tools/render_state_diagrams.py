#!/usr/bin/env python3
"""Pre-render the small Mermaid stateDiagram sources to static SVG with Graphviz.

Graphviz is only needed when changing a .mmd source. Viewing released documents
uses the committed SVG files and has no runtime Graphviz dependency.
"""
from __future__ import annotations
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE_DIR = ROOT / 'data' / 'res' / 'diagrams' / 'state'
MEDIA_DIRS = {'gdd': ROOT / 'data' / 'res' / 'media' / 'gdd', 'tdd': ROOT / 'data' / 'res' / 'media' / 'tdd'}


def quote_dot(value: str) -> str:
    escaped = value.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
    return f'"{escaped}"'


def parse_state_diagram(source: str) -> tuple[set[str], list[tuple[str, str, str]]]:
    states: set[str] = set()
    edges: list[tuple[str, str, str]] = []
    start_index = end_index = 0
    for line in source.splitlines():
        match = re.match(r'\s*(.*?)\s+-->\s+(.*?)(?::\s*(.*))?\s*$', line)
        if not match:
            continue
        start, end, label = match.groups()
        label = label or ''
        if start == '[*]':
            start = f'__start_{start_index}'
            start_index += 1
        if end == '[*]':
            end = f'__end_{end_index}'
            end_index += 1
        states.update((start, end))
        edges.append((start, end, label))
    if not edges:
        raise ValueError('No state transitions found in Mermaid source.')
    return states, edges


def render(source_path: Path, output_path: Path, dot_executable: str) -> None:
    source = source_path.read_text(encoding='utf-8')
    states, edges = parse_state_diagram(source)
    lines = [
        'digraph StateDiagram {',
        'graph [rankdir=TB, bgcolor="white", pad="0.28", nodesep="0.48", ranksep="0.58", splines=true, fontname="Arial"];',
        'node [shape=box, style="rounded,filled", fillcolor="#eef5fb", color="#6f8ca5", penwidth=1.6, fontname="Arial", fontsize=12, margin="0.18,0.12"];',
        'edge [color="#647b90", penwidth=1.4, arrowsize=0.75, fontname="Arial", fontsize=10];',
    ]
    for state in sorted(states):
        if state.startswith('__start_'):
            lines.append(f'{quote_dot(state)} [label="", shape=circle, width=0.16, height=0.16, fixedsize=true, fillcolor="#1e8a62", color="#1e8a62"];')
        elif state.startswith('__end_'):
            lines.append(f'{quote_dot(state)} [label="", shape=doublecircle, width=0.18, height=0.18, fixedsize=true, fillcolor="#1e8a62", color="#1e8a62"];')
        else:
            label = '\n'.join(textwrap.wrap(state.replace('_', ' '), 22))
            lines.append(f'{quote_dot(state)} [label={quote_dot(label)}];')
    for start, end, label in edges:
        wrapped = '\n'.join(textwrap.wrap(label, 30))
        lines.append(f'{quote_dot(start)} -> {quote_dot(end)} [label={quote_dot(wrapped)}];')
    lines.append('}')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run([dot_executable, '-Tsvg'], input='\n'.join(lines), text=True,
                            capture_output=True, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Graphviz rendering failed.')
    output_path.write_text(result.stdout, encoding='utf-8')


def output_for(source: Path) -> Path:
    # The infection timeline is a separately authored SVG. Its state-machine
    # source must render to a distinct file so regeneration preserves the timeline.
    outputs = {
        'gdd-boundary-anchor-state': MEDIA_DIRS['gdd'] / 'boundary-anchor-state.svg',
        'gdd-infection-state': MEDIA_DIRS['gdd'] / 'infection-state-machine.svg',
        'gdd-round-and-turn-state': MEDIA_DIRS['gdd'] / 'round-and-turn-state.svg',
        'tdd-connection-state': MEDIA_DIRS['tdd'] / 'connection-state.svg',
    }
    try:
        return outputs[source.stem]
    except KeyError as error:
        raise ValueError(f'Unknown state diagram source: {source.name}') from error


def main() -> int:
    sources = sorted(STATE_DIR.glob('*.mmd'))
    if not sources:
        raise SystemExit(f'No Mermaid state sources found in {STATE_DIR}')
    dot = shutil.which('dot')
    if not dot:
        raise SystemExit('Graphviz dot was not found. Install Graphviz to regenerate the committed state SVGs.')
    for source in sources:
        output = output_for(source)
        render(source, output, dot)
        print(f'Rendered {output.relative_to(ROOT)}')
    print(f'State diagrams: {len(sources)} source(s) rendered.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
