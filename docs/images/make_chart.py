"""Draws the README's results chart (recall@10 per ladder rung) as two SVGs, light and dark.

Numbers are read from each run's metrics.json, never typed by hand.
Run from the repo root: python -I docs/images/make_chart.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

# (label, run folder, note shown under the label, is_live)
RUNGS = [
    ("R0  BM25 keyword", "R0-bm25-retrieval__20261122-015512", "baseline", False),
    ("R1  Vector only", "R1-vector-fixed-efc200-retrieval__20261125-070817", "fixed 400-token chunks", False),
    ("R2  Vector only", "R2-vector-source-retrieval__20261128-062653", "source-aware chunks", False),
    ("R3  Hybrid + RRF", "R3-hybrid-fixed-retrieval__20261125-093617", "live today", True),
    ("R4  + reranker", "R4-rerank-bge-reranker-v2-m3-int8-c50-retrieval__20261129-082233", "too slow to serve on CPU", False),
]

THEMES = {
    "light": {"bg": "#ffffff", "ink": "#191919", "ink2": "#666666", "grid": "#e7e7e7", "accent": "#257de0", "rest": "#b9c3cf"},
    "dark": {"bg": "#191919", "ink": "#efefef", "ink2": "#9c9c9c", "grid": "#303030", "accent": "#338ced", "rest": "#4a5563"},
}


def load():
    rows = []
    for label, folder, note, live in RUNGS:
        m = json.loads((ROOT / "results" / folder / "metrics.json").read_text(encoding="utf-8"))
        rows.append((label, note, live, m["metrics"]["recall@10"]))
    return rows


def svg(rows, t):
    W, left, right, top, bar_h, gap = 760, 230, 70, 64, 30, 16
    plot_w = W - left - right
    H = top + len(rows) * (bar_h + gap) + 36
    x = lambda v: left + v * plot_w  # recall is 0..1
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" role="img" '
           f'aria-label="Recall at 10 per ladder rung on the 100-question dev slice">',
           f'<rect width="{W}" height="{H}" fill="{t["bg"]}"/>',
           f'<text x="24" y="30" font-size="16" font-weight="600" fill="{t["ink"]}">Retrieval recall@10 by rung</text>',
           f'<text x="24" y="50" font-size="12" fill="{t["ink2"]}">Share of the expected documents found in the top 10 · '
           f'fixed 100-question dev slice · EnterpriseRAG-Bench</text>']
    base = top + len(rows) * (bar_h + gap) - gap + 8
    for v in (0, 0.25, 0.5, 0.75, 1.0):  # recessive grid
        out.append(f'<line x1="{x(v):.1f}" y1="{top - 6}" x2="{x(v):.1f}" y2="{base}" stroke="{t["grid"]}" stroke-width="1"/>')
        out.append(f'<text x="{x(v):.1f}" y="{base + 16}" font-size="11" text-anchor="middle" fill="{t["ink2"]}">{v:.2f}</text>')
    for i, (label, note, live, rec) in enumerate(rows):
        y = top + i * (bar_h + gap)
        color = t["accent"] if live else t["rest"]
        w = x(rec) - left
        # bar with a rounded data end, anchored square at the baseline
        out.append(f'<path d="M{left},{y} h{w - 4:.1f} a4,4 0 0 1 4,4 v{bar_h - 8} a4,4 0 0 1 -4,4 h{-(w - 4):.1f} z" fill="{color}"/>')
        out.append(f'<text x="{left - 12}" y="{y + 13}" font-size="13" font-weight="{600 if live else 500}" '
                   f'text-anchor="end" fill="{t["ink"]}">{label}</text>')
        out.append(f'<text x="{left - 12}" y="{y + 27}" font-size="11" text-anchor="end" fill="{t["ink2"]}">{note}</text>')
        out.append(f'<text x="{x(rec) + 8:.1f}" y="{y + bar_h / 2 + 4.5:.1f}" font-size="13" '
                   f'font-weight="{600 if live else 400}" fill="{t["ink"]}">{rec:.3f}</text>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    rows = load()
    for name, theme in THEMES.items():
        (OUT / f"recall-by-rung-{name}.svg").write_text(svg(rows, theme), encoding="utf-8")
    for r in rows:
        print(f"{r[0]:<20} recall@10={r[3]:.3f}")
