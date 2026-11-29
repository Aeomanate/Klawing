#!/usr/bin/env python3
"""Render project-owned schematic diagrams from the DesignDocs JSON scene format.

The source of every schematic is data/res/diagrams/**/*.json. This renderer uses only
Python's standard library and emits accessible, responsive SVG. No raster artwork
or embedded screenshots are used by generated diagrams.
"""
from __future__ import annotations
import argparse, html, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PALETTE = {
    "ink": "#183247", "muted": "#617789", "line": "#9bb1c0",
    "paper": "#f8fbfd", "panel": "#ffffff", "blue": "#2b83c6",
    "blue_light": "#d9eefb", "teal": "#13a89e", "teal_light": "#d8f4f0",
    "pink": "#e84d91", "pink_light": "#fde1ed", "orange": "#e59b38",
    "orange_light": "#fff0d6", "green": "#269b72", "green_light": "#def5e9",
    "red": "#d85b61", "grey": "#e8eef2", "white": "#ffffff",
}

def esc(v): return html.escape(str(v), quote=True)
def color(v): return PALETTE.get(v, v)

def render(spec: dict) -> str:
    w, h = spec.get("width", 1200), spec.get("height", 520)
    title = spec.get("title", "Klawing diagram")
    desc = spec.get("description", "Schematic illustration generated from a JSON scene definition.")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
           '<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto"><path d="M0,0 L0,6 L9,3 z" fill="#617789"/></marker></defs>',
           f'<title id="title">{esc(title)}</title><desc id="desc">{esc(desc)}</desc>',
           f'<rect width="{w}" height="{h}" rx="24" fill="{PALETTE["paper"]}"/>']
    for s in spec.get("shapes", []):
        typ=s["type"]
        if typ=="rect":
            x,y,ww,hh=s["x"],s["y"],s["w"],s["h"]
            out.append(f'<rect x="{x}" y="{y}" width="{ww}" height="{hh}" rx="{s.get("r",16)}" fill="{color(s.get("fill","panel"))}" stroke="{color(s.get("stroke","line"))}" stroke-width="{s.get("sw",3)}"/>')
        elif typ=="circle":
            out.append(f'<circle cx="{s["x"]}" cy="{s["y"]}" r="{s["r"]}" fill="{color(s.get("fill","teal"))}" stroke="{color(s.get("stroke","white"))}" stroke-width="{s.get("sw",2)}"/>')
        elif typ in ("line","arrow"):
            marker=' marker-end="url(#arrow)"' if typ=="arrow" or s.get("arrow") else ''
            dash=' stroke-dasharray="10 8"' if s.get("dash") else ''
            out.append(f'<line x1="{s["x1"]}" y1="{s["y1"]}" x2="{s["x2"]}" y2="{s["y2"]}" stroke="{color(s.get("stroke","line"))}" stroke-width="{s.get("sw",4)}"{marker}{dash}/>')
        elif typ=="poly":
            pts=' '.join(f'{x},{y}' for x,y in s["points"])
            out.append(f'<polygon points="{pts}" fill="{color(s.get("fill","blue_light"))}" fill-opacity="{s.get("opacity",1)}" stroke="{color(s.get("stroke","blue"))}" stroke-width="{s.get("sw",5)}" stroke-linejoin="round"/>')
        elif typ=="text":
            anchor=s.get("anchor","middle")
            out.append(f'<text x="{s["x"]}" y="{s["y"]}" text-anchor="{anchor}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="{s.get("size",24)}" font-weight="{s.get("weight",600)}" fill="{color(s.get("fill","ink"))}">{esc(s["text"])}</text>')
        elif typ=="path":
            out.append(f'<path d="{esc(s["d"])}" fill="{color(s.get("fill","none"))}" stroke="{color(s.get("stroke","blue"))}" stroke-width="{s.get("sw",5)}" stroke-linecap="round" stroke-linejoin="round"/>')
    out.append('</svg>')
    return '\n'.join(out)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--check',action='store_true'); ap.add_argument('--only')
    args=ap.parse_args(); specs=sorted((ROOT/'data'/'res'/'diagrams').rglob('*.json'))
    if args.only: specs=[p for p in specs if args.only in p.stem]
    errors=[]; rendered=0
    for path in specs:
        try:
            spec=json.loads(path.read_text(encoding='utf-8'))
            svg=render(spec)
            target=ROOT/spec['output']
            if not args.check:
                target.parent.mkdir(parents=True,exist_ok=True); target.write_text(svg,encoding='utf-8')
            elif not target.exists() or target.read_text(encoding='utf-8') != svg:
                errors.append(f'{path.relative_to(ROOT)}: generated SVG is missing or stale')
            rendered+=1
        except Exception as exc: errors.append(f'{path}: {exc}')
    print(f'Diagrams: {rendered} processed; {len(errors)} issue(s)')
    for e in errors: print(f'ERROR: {e}')
    return 1 if errors else 0
if __name__=='__main__': raise SystemExit(main())
