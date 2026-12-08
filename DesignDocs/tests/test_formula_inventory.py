"""The technical document must retain a complete, unique numbered formula set."""
from __future__ import annotations

import html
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
    assert len(numbers) == 113
    assert set(numbers) == set(range(1, 114))
    assert len(numbers) == len(set(numbers))


def test_projectile_baseline_uses_constant_speed_and_specular_reflection():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert r'\mathbf{p}(t)=\mathbf{p}_0+\mathbf{v}_0t' in source
    assert r'\mathbf{v}_{\text{out}}=\mathbf{v}_{\text{in}}-2(\mathbf{v}_{\text{in}}\cdot\mathbf{n})\mathbf{n}' in source
    assert 'с постоянной скоростью по прямому отрезку между контактами' in source
    assert 'Формула сохраняет модуль скорости' in source
    assert 'CharacterContact' in source


def test_character_scale_and_adaptive_cell_scale_are_defined_once():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert 'CellScaleRatio_c=\\sqrt{A_{cur,c}/A_{rest,c}}' in source
    assert 'D_{cpx}=2\\sqrt{A_{mask}/\\pi}' in source
    assert 'TensionVisualIntensity=clamp' in source
    assert 'TensionVisualIntensity_i' not in source
    assert 'Эквивалентный диаметр сохраняет площадь маски' in source

def test_layer_opacity_combines_selected_paint_and_spatial_factors():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert r'\alpha_{l,i}(p)=\alpha_{tgt}\cdot\text{LayerPaintShare}\cdot k_{\text{opa}}\cdot K_{\text{expl}}\cdot\alpha_i(p)' in source
    assert 'LayerPaintShare`, заданному в GDD' in source
    gdd = html.unescape((ROOT / 'data' / 'source' / 'GDD.md').read_text(encoding='utf-8'))
    assert 'вычисляется как `1 / LayerCount`' in gdd
    assert '0.25 (25% при `LayerCount = 4`)' in gdd
    assert 'K_expl' in source and 'ExplosionOpacityFactor' in source
    assert r'\mathit{D}_{\text{spot}}' in source and '2 × PaintSupportRadius' in source


def test_platform_solver_epsilon_is_a_tdd_length_tolerance():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert '`PlatformSolverEpsilon` из GDD' not in source
    assert '`PlatformSolverEpsilon` из внутренней таблицы технических параметров TDD' in source
    epsilon_row = next(line for line in source.splitlines() if line.startswith('|') and '`PlatformSolverEpsilon`' in line)
    assert 'игровых пикселях' in epsilon_row


def test_platform_motion_reference_uses_accepted_character_speed():
    gdd = (ROOT / 'data' / 'source' / 'GDD.md').read_text(encoding='utf-8')
    tdd = (ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8')
    assert 'скорость фактического движения персонажа, при которой платформа достигает полного упреждения' in gdd
    assert 'модуль скорости фактического принятого движения персонажа' in tdd


def test_auto_shrink_speed_scope_does_not_hide_residual_inertia():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert 'а не суммарное перемещение узла' in source
    assert 'затухающее свободное смещение' in source


def test_clean_pixel_receives_full_brush_work():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert r'\Delta\alpha_{rem}=q_{pnt}\cdot(1-k(\alpha_e^0))' in source
    assert r'\Delta\alpha_{add}=q_{pnt}\cdot k(\alpha_e^0)' in source
    assert r'k(\alpha)=\begin{cases}1-\text{OppositePaintSplitFraction},&\alpha>0\\1,&\alpha=0\end{cases}' in source


def test_aim_drag_ratio_converts_character_diameters_to_game_pixels():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert r'\mathit{x}_{\text{drag}}\text{ = }\frac{\mathit{d}_{\text{pull}}}{\mathit{r}_{\text{aim}}\cdot D_{\text{cpx}}}' in source
    assert 'число игровых пикселей на один эквивалентный диаметр' in source
    assert 'основной радиус прицела из GDD, заданный в диаметрах персонажа' in source


def test_paint_support_radius_converts_character_diameters_to_game_pixels():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert r'r_{\text{pnt}}=r_{\text{base}}\cdot D_{\text{cpx}}\cdot k_{\text{rad}}\cdot\sqrt{1-L_{\text{tot}}}\cdot\sqrt{k_{\text{area}}}' in source
    assert 'BaseLandingRadiusDiameters` из GDD задаёт ' in source
    assert r'\mathit{r}_{\text{base}}' in source
    assert 'PaintSupportRadius` (' in source
    assert r'\mathit{r}_{\text{pnt}}' in source


def test_launch_speed_converts_character_diameters_to_game_pixels():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert r'v_{\text{lpx}}=D_{\text{cpx}}\cdot\left(v_{\min}+(v_{\max}-v_{\min})s_{\text{frc}}\right)' in source
    assert 'LaunchSpeedPixelsPerSecond' in source
    assert r'\mathit{v}_{\text{min}}' in source and r'\mathit{v}_{\text{max}}' in source
    assert 'остаются в диаметрах тела в секунду' in source


def test_platform_body_diameter_parameters_convert_to_world_pixels():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert 'PlatformSafetyMargin` задаёт минимальное расстояние' in source
    assert 'его значение переводится умножением на ' in source and 'из формулы (110)' in source
    assert 'PlatformManualAnchorSelectionRadius`, переведённом в игровые пиксели умножением на ' in source
    assert r'D_{\text{cpx}}' in source
    assert 'PlatformAnchorWaveSpeed` задана в диаметрах тела в секунду и переводится в игровые пиксели в секунду' in source


def test_full_enemy_cell_movement_cost_unit_matches_formula_108():
    gdd = (ROOT / 'data' / 'source' / 'GDD.md').read_text(encoding='utf-8')
    tdd = (ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8')
    row = next(line for line in gdd.splitlines() if '`PlatformFullEnemyCellMovementFuelCost`' in line)
    assert 'единицы топлива / полностью чужую ячейку / диаметр движения' in row
    assert 'Каждая полностью чужая ячейка добавляет расход' in row
    assert 'количество полностью чужих ячеек на платформе' in tdd
    assert 'расход на одну такую ячейку за один диаметр движения' in tdd


def test_layer_opacity_integral_has_stable_circle_and_pixel_quadrature_paths():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert 'J(k*q) / J(k)' in source
    assert 'H(k*q) / H(k)' in source
    assert 'return -expm1(-z) - z * exp(-z)' in source
    assert 'minimum_layer_radius' in source and 'pixel_weight = pixel_coverage * exp(-k * (pixel_radius - minimum_layer_radius))' in source
    assert 'компенсированным суммированием' in source
    assert 'нельзя задавать малое фиксированное число итераций' in source


def test_platform_target_response_uses_stable_exponential_step():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert '`std::expm1`' in source
    assert 'при малом положительном отношении длительности шага' in source


def test_platform_velocity_damping_is_independent_of_tick_rate():
    import math

    gdd = (ROOT / 'data' / 'source' / 'GDD.md').read_text(encoding='utf-8')
    tdd = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    row = next(line for line in gdd.splitlines() if line.startswith('|') and '`PlatformVelocityDamping`' in line)
    assert '1/с' in row and '`13.3886130789`' in row
    assert r'\Delta x_i=\exp(-k_{vel}\Delta t)(x_i-x_i^{prev})' in tdd
    assert 'не зависит от `SimulationTickRate`' in tdd
    rate = 13.3886130789
    for tick_rate in (30, 60, 120, 144):
        per_tick = math.exp(-rate / tick_rate)
        assert math.isclose(per_tick ** tick_rate, math.exp(-rate), rel_tol=1e-12)
    assert math.isclose(math.exp(-rate / 60), 0.8, rel_tol=1e-9)


def test_platform_future_stage_names_its_time_integration_method():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert 'позиционную схему прогноза типа Verlet' in source
    assert 'итерационные проекции ограничений XPBD' in source
    assert 'числа проходов XPBD' in source and 'порядка ограничений' in source

def test_projectile_numeric_contract_uses_float_storage_and_double_geometry():
    source = html.unescape((ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8'))
    assert 'хранятся в `float` (`IEEE 754 binary32`)' in source
    assert 'вычисляются в `double` (`IEEE 754 binary64`)' in source
    assert 'квадратов длин, скалярных произведений, делений, квадратных корней и нормализации' in source
    assert 'Граница тика с индексом `k` вычисляется непосредственно из индекса в `double`' in source
    assert 'не используют фиксированную точку или 128-битные целые' in source
    numeric_section = source.split('Мировые координаты снаряда', 1)[1].split('В состоянии `ResolvingFlights`', 1)[0]
    assert 'Q16.16' not in numeric_section and 'Q32.32' not in numeric_section
