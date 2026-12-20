#!/usr/bin/env python3
"""Render project-owned schematic diagrams from the DesignDocs JSON scene format.

The source of every schematic is data/res/diagrams/**/*.json. This renderer uses only
Python's standard library and emits accessible, responsive SVG. No raster artwork
or embedded screenshots are used by generated diagrams.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PALETTE = {
    "ink": "#183247",
    "muted": "#617789",
    "line": "#9bb1c0",
    "paper": "#f8fbfd",
    "panel": "#ffffff",
    "blue": "#2b83c6",
    "blue_light": "#d9eefb",
    "teal": "#13a89e",
    "teal_light": "#d8f4f0",
    "pink": "#e84d91",
    "pink_light": "#fde1ed",
    "orange": "#e59b38",
    "orange_light": "#fff0d6",
    "green": "#269b72",
    "green_light": "#def5e9",
    "red": "#d85b61",
    "grey": "#e8eef2",
    "white": "#ffffff",
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def color(value: str) -> str:
    return PALETTE.get(value, value)


def render(spec: dict) -> str:
    width, height = spec.get("width", 1200), spec.get("height", 520)
    title = spec.get("title", "Klawing diagram")
    description = spec.get(
        "description",
        "Schematic illustration generated from a JSON scene definition.",
    )
    has_shader = any(
        shape.get("shaderSweep") or shape.get("fill") == "shader"
        for shape in spec.get("shapes", [])
    )
    marker_defs = (
        '<defs><marker id="arrow" markerWidth="10" markerHeight="10" '
        'refX="8" refY="3" orient="auto"><path d="M0,0 L0,6 L9,3 z" '
        'fill="#617789"/></marker>'
    )
    if has_shader:
        marker_defs += (
            '<linearGradient id="shaderGradient" x1="0" y1="0" x2="1" y2="0">'
            '<stop offset="0" stop-color="#13a89e" stop-opacity="0.12"/>'
            '<stop offset="0.5" stop-color="#ffffff" stop-opacity="0.95"/>'
            '<stop offset="1" stop-color="#e84d91" stop-opacity="0.12"/>'
            '</linearGradient>'
        )
    marker_defs += '</defs>'
    output = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        'role="img" aria-labelledby="title desc">',
        marker_defs,
    ]
    if any(shape.get("shaderSweep") for shape in spec.get("shapes", [])):
        output.append(
            '<style>@keyframes shader-sweep{0%{transform:translateX(-100px);opacity:.2}'
            '50%{opacity:.85}100%{transform:translateX(100px);opacity:.2}}'
            '.shader-sweep{animation:shader-sweep 3.2s ease-in-out infinite;'
            'transform-box:fill-box;transform-origin:center}'
            '@media(prefers-reduced-motion:reduce){.shader-sweep{animation:none;opacity:.28}}</style>'
        )
    output.extend([
        f'<title id="title">{esc(title)}</title>'
        f'<desc id="desc">{esc(description)}</desc>',
        f'<rect width="{width}" height="{height}" rx="24" fill="{PALETTE["paper"]}"/>',
    ])

    for shape in spec.get("shapes", []):
        shape_type = shape["type"]
        if shape_type == "rect":
            x, y, rect_width, rect_height = (
                shape["x"],
                shape["y"],
                shape["w"],
                shape["h"],
            )
            if shape.get("shaderSweep") or shape.get("fill") == "shader":
                fill = "url(#shaderGradient)" if shape.get("fill") == "shader" else color(shape.get("fill", "panel"))
                animation_class = ' class="shader-sweep" data-animated="true"' if shape.get("shaderSweep") else ""
                output.append(
                    f'<rect x="{x}" y="{y}" width="{rect_width}" height="{rect_height}" '
                    f'rx="{shape.get("r", 16)}" fill="{fill}" '
                    f'opacity="{shape.get("opacity", 1)}" '
                    f'stroke="{color(shape.get("stroke", "line"))}" '
                    f'stroke-width="{shape.get("sw", 3)}"{animation_class}/>'
                )
            else:
                output.append(
                    f'<rect x="{x}" y="{y}" width="{rect_width}" height="{rect_height}" '
                    f'rx="{shape.get("r", 16)}" '
                    f'fill="{color(shape.get("fill", "panel"))}" '
                    f'stroke="{color(shape.get("stroke", "line"))}" '
                    f'stroke-width="{shape.get("sw", 3)}"/>'
                )
        elif shape_type == "circle":
            output.append(
                f'<circle cx="{shape["x"]}" cy="{shape["y"]}" r="{shape["r"]}" '
                f'fill="{color(shape.get("fill", "teal"))}" '
                f'stroke="{color(shape.get("stroke", "white"))}" '
                f'stroke-width="{shape.get("sw", 2)}"/>'
            )
        elif shape_type in ("line", "arrow"):
            marker = (
                ' marker-end="url(#arrow)"'
                if shape_type == "arrow" or shape.get("arrow")
                else ""
            )
            dash = ' stroke-dasharray="10 8"' if shape.get("dash") else ""
            output.append(
                f'<line x1="{shape["x1"]}" y1="{shape["y1"]}" '
                f'x2="{shape["x2"]}" y2="{shape["y2"]}" '
                f'stroke="{color(shape.get("stroke", "line"))}" '
                f'stroke-width="{shape.get("sw", 4)}"{marker}{dash}/>'
            )
        elif shape_type == "poly":
            points = " ".join(f"{x},{y}" for x, y in shape["points"])
            output.append(
                f'<polygon points="{points}" '
                f'fill="{color(shape.get("fill", "blue_light"))}" '
                f'fill-opacity="{shape.get("opacity", 1)}" '
                f'stroke="{color(shape.get("stroke", "blue"))}" '
                f'stroke-width="{shape.get("sw", 5)}" stroke-linejoin="round"/>'
            )
        elif shape_type == "text":
            anchor = shape.get("anchor", "middle")
            output.append(
                f'<text x="{shape["x"]}" y="{shape["y"]}" text-anchor="{anchor}" '
                'font-family="Inter,Segoe UI,Arial,sans-serif" '
                f'font-size="{shape.get("size", 24)}" '
                f'font-weight="{shape.get("weight", 600)}" '
                f'fill="{color(shape.get("fill", "ink"))}">'
                f'{esc(shape["text"])}</text>'
            )
        elif shape_type == "path":
            output.append(
                f'<path d="{esc(shape["d"])}" '
                f'fill="{color(shape.get("fill", "none"))}" '
                f'stroke="{color(shape.get("stroke", "blue"))}" '
                f'stroke-width="{shape.get("sw", 5)}" '
                'stroke-linecap="round" stroke-linejoin="round"/>'
            )

    output.append("</svg>")
    return "\n".join(output)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--only")
    args = parser.parse_args()

    specs = sorted((ROOT / "data" / "res" / "diagrams").rglob("*.json"))
    if args.only:
        specs = [path for path in specs if args.only in path.stem]

    errors = []
    rendered = 0
    for path in specs:
        try:
            spec = json.loads(path.read_text(encoding="utf-8"))
            svg = render(spec)
            target = ROOT / spec["output"]
            if not args.check:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(svg, encoding="utf-8")
            elif not target.exists() or target.read_text(encoding="utf-8") != svg:
                errors.append(f"{path.relative_to(ROOT)}: generated SVG is missing or stale")
            rendered += 1
        except Exception as exc:
            errors.append(f"{path}: {exc}")

    print(f"Diagrams: {rendered} processed; {len(errors)} issue(s)")
    for error in errors:
        print(f"ERROR: {error}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
