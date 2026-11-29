"""The technical document must retain a complete, unique numbered formula set."""
from __future__ import annotations

from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]


def test_tdd_block_formulas_are_unique_and_complete():
    html = BeautifulSoup((ROOT / 'data' / 'TDD.html').read_text(encoding='utf-8'), 'html.parser')
    formulas = html.select('#doc-content math[display="block"]')
    numbers = []
    for formula in formulas:
        values = [node.get_text(strip=True) for node in formula.find_all('mn')]
        assert values and values[-1].isdigit(), f'Block formula has no final number: {formula}'
        numbers.append(int(values[-1]))
    assert len(numbers) == 111
    assert set(numbers) == set(range(1, 112))
    assert len(numbers) == len(set(numbers))


def test_character_scale_and_adaptive_cell_scale_are_defined_once():
    source = (ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8')
    assert 'CellScaleRatio_c=\\sqrt{A_{cur,c}/A_{rest,c}}' in source
    assert 'D_{cpx}=2\\sqrt{A_{mask}/\\pi}' in source
    assert 'TensionVisualIntensity=clamp' in source
    assert 'TensionVisualIntensity_i' not in source
    assert 'Эквивалентный диаметр сохраняет площадь маски' in source

def test_layer_opacity_combines_selected_paint_and_spatial_factors():
    source = (ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8')
    assert r'\alpha_{l,i}(p)=\alpha_{tgt}\cdot\text{LayerPaintShare}\cdot k_{\text{opa}}\cdot f_{\text{rad}}(\rho)\cdot K_{\text{expl}}\cdot\alpha_i(p)' in source
    assert 'LayerPaintShare = 1 / LayerCount' in source
    assert 'K_expl' in source and 'ExplosionOpacityFactor' in source
    assert 'D_spot' in source and '2 × PaintSupportRadius' in source
