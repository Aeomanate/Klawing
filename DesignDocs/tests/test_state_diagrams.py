"""Static SVG rendering checks for Mermaid state-diagram sources."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = ROOT / 'data' / 'res' / 'diagrams' / 'state'


def test_each_mermaid_state_source_has_a_readable_static_svg():
    sources = sorted(STATE_DIR.glob('*.mmd'))
    assert len(sources) == 4
    for source in sources:
        name = source.stem
        if name.startswith('gdd-'):
            output = ROOT / 'data' / 'res' / 'media' / 'gdd' / (name.removeprefix('gdd-').replace('-state', '') + '-state.svg')
        else:
            output = ROOT / 'data' / 'res' / 'media' / 'tdd' / (name.removeprefix('tdd-').replace('-state', '') + '-state.svg')
        assert output.is_file(), f'Missing pre-rendered SVG for {source.name}'
        svg = output.read_text(encoding='utf-8')
        assert '<svg' in svg and '<text' in svg
        expected_label = {
            'gdd-boundary-anchor-state': 'Free',
            'gdd-infection-state': 'Clean',
            'gdd-round-and-turn-state': 'First turn',
            'tdd-connection-state': 'Connected',
        }[name]
        assert expected_label in svg
        assert not any('\u0400' <= char <= '\u04FF' for char in source.read_text(encoding='utf-8'))
    for name in ('GDD.md', 'TDD.md'):
        text = (ROOT / 'data' / 'source' / name).read_text(encoding='utf-8')
        assert '```mermaid' not in text, f'{name} still contains unrendered Mermaid source'
    result = subprocess.run(
        [sys.executable, str(ROOT / 'editor' / 'tools' / 'render_state_diagrams.py'), '--check'],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
