"""Static HTML report generator for the Public Health Dashboard.

Streamlit needs a running server, which makes automated verification awkward.
This module renders the *same* KPIs and charts into a single self-contained
HTML file using only the Python standard library (csv + hand-built SVG), so
the dashboard can be produced and reviewed without installing or running
Streamlit.

Usage:
    python generate_static_report.py --demo
    python generate_static_report.py --out out/index.html --district Bhopal
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import os
from collections import defaultdict, OrderedDict

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# Coverage below this (%) is treated as "under target".
COVERAGE_TARGET = 90.0


# --------------------------------------------------------------------------- #
# Data loading (stdlib csv)
# --------------------------------------------------------------------------- #
def _load_csv(name):
    path = os.path.join(DATA_DIR, name)
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_data():
    return {
        "immunization": _load_csv("immunization_coverage.csv"),
        "drug_stock": _load_csv("drug_stock.csv"),
        "surveillance": _load_csv("disease_surveillance.csv"),
    }


# --------------------------------------------------------------------------- #
# Analytics
# --------------------------------------------------------------------------- #
def coverage_by_district(rows):
    """Weighted mean coverage (achieved / target) per district."""
    agg = defaultdict(lambda: [0, 0])  # district -> [achieved, target]
    for r in rows:
        agg[r["district"]][0] += int(r["achieved"])
        agg[r["district"]][1] += int(r["target"])
    out = OrderedDict()
    for district in sorted(agg):
        achieved, target = agg[district]
        out[district] = round(100.0 * achieved / target, 1) if target else 0.0
    return out


def drug_reorder_alerts(rows):
    """Annotate each drug row with a stock status and months-of-cover."""
    enriched = []
    for r in rows:
        soh = int(r["stock_on_hand"])
        mc = int(r["avg_monthly_consumption"])
        reorder = int(r["reorder_level"])
        months = round(soh / mc, 1) if mc else float("inf")
        if soh <= reorder * 0.5:
            status = "CRITICAL"
        elif soh <= reorder:
            status = "REORDER"
        else:
            status = "OK"
        enriched.append({**r, "months_cover": months, "status": status})
    order = {"CRITICAL": 0, "REORDER": 1, "OK": 2}
    enriched.sort(key=lambda x: (order[x["status"]], x["months_cover"]))
    return enriched


def surveillance_series(rows):
    """Return {(district, disease): OrderedDict(week -> cases)} plus sorted weeks."""
    weeks = sorted({r["week_ending"] for r in rows})
    series = defaultdict(lambda: OrderedDict((w, 0) for w in weeks))
    for r in rows:
        key = (r["district"], r["disease"])
        series[key][r["week_ending"]] = int(r["cases"])
    return series, weeks


# --------------------------------------------------------------------------- #
# Tiny SVG chart helpers (no dependencies)
# --------------------------------------------------------------------------- #
def _esc(s):
    return html.escape(str(s), quote=True)


def svg_bar_chart(data, target=COVERAGE_TARGET, width=760, bar_h=26, gap=10):
    labels = list(data.keys())
    height = len(labels) * (bar_h + gap) + 40
    left = 130
    plot_w = width - left - 60
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" '
             f'aria-label="Immunization coverage by district" '
             f'style="max-width:100%;height:auto;font-family:inherit">']
    # target guide line
    tx = left + plot_w * (target / 100.0)
    parts.append(f'<line x1="{tx:.1f}" y1="20" x2="{tx:.1f}" y2="{height-20}" '
                 f'stroke="#c0392b" stroke-dasharray="4 4" stroke-width="1"/>')
    parts.append(f'<text x="{tx:.1f}" y="14" fill="#c0392b" font-size="11" '
                 f'text-anchor="middle">target {target:g}%</text>')
    y = 30
    for label in labels:
        pct = data[label]
        w = plot_w * (pct / 100.0)
        colour = "#27ae60" if pct >= target else ("#e67e22" if pct >= 80 else "#c0392b")
        parts.append(f'<text x="{left-8}" y="{y+bar_h*0.7:.0f}" text-anchor="end" '
                     f'font-size="12" fill="var(--fg)">{_esc(label)}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{w:.1f}" height="{bar_h}" '
                     f'rx="3" fill="{colour}"/>')
        parts.append(f'<text x="{left+w+6:.1f}" y="{y+bar_h*0.7:.0f}" '
                     f'font-size="12" fill="var(--fg)">{pct:g}%</text>')
        y += bar_h + gap
    parts.append("</svg>")
    return "".join(parts)


_LINE_COLOURS = ["#2980b9", "#c0392b", "#27ae60", "#8e44ad", "#e67e22", "#16a085"]


def svg_line_chart(series, weeks, width=760, height=320):
    left, bottom, top, right = 50, 40, 30, 20
    plot_w = width - left - right
    plot_h = height - bottom - top
    max_v = max((max(vals.values()) for vals in series.values()), default=1) or 1
    n = len(weeks)
    step = plot_w / max(n - 1, 1)

    def x(i):
        return left + i * step

    def y(v):
        return top + plot_h - (v / max_v) * plot_h

    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" '
             f'aria-label="Disease surveillance trend" '
             f'style="max-width:100%;height:auto;font-family:inherit">']
    # axes
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" '
                 f'stroke="var(--grid)" stroke-width="1"/>')
    parts.append(f'<line x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" '
                 f'y2="{top+plot_h}" stroke="var(--grid)" stroke-width="1"/>')
    # y gridlines
    for frac in (0.0, 0.5, 1.0):
        gv = max_v * frac
        gy = y(gv)
        parts.append(f'<line x1="{left}" y1="{gy:.1f}" x2="{left+plot_w}" '
                     f'y2="{gy:.1f}" stroke="var(--grid)" stroke-width="0.5" '
                     f'stroke-dasharray="2 3"/>')
        parts.append(f'<text x="{left-6}" y="{gy+4:.1f}" text-anchor="end" '
                     f'font-size="10" fill="var(--muted)">{gv:.0f}</text>')
    # x labels (short mm-dd)
    for i, w in enumerate(weeks):
        if n <= 8 or i % 2 == 0:
            parts.append(f'<text x="{x(i):.1f}" y="{top+plot_h+16:.0f}" '
                         f'text-anchor="middle" font-size="9" '
                         f'fill="var(--muted)">{_esc(w[5:])}</text>')
    # lines
    for idx, (key, vals) in enumerate(series.items()):
        colour = _LINE_COLOURS[idx % len(_LINE_COLOURS)]
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals.values()))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{colour}" '
                     f'stroke-width="2"/>')
        last_i = n - 1
        last_v = list(vals.values())[-1]
        parts.append(f'<circle cx="{x(last_i):.1f}" cy="{y(last_v):.1f}" r="3" '
                     f'fill="{colour}"/>')
    parts.append("</svg>")
    # legend
    legend = ['<div class="legend">']
    for idx, key in enumerate(series):
        colour = _LINE_COLOURS[idx % len(_LINE_COLOURS)]
        legend.append(f'<span class="lg"><i style="background:{colour}"></i>'
                      f'{_esc(key[0])} &middot; {_esc(key[1])}</span>')
    legend.append("</div>")
    return "".join(parts) + "".join(legend)


# --------------------------------------------------------------------------- #
# HTML assembly
# --------------------------------------------------------------------------- #
def _kpi_card(label, value, sub=""):
    return (f'<div class="kpi"><div class="kpi-val">{_esc(value)}</div>'
            f'<div class="kpi-lbl">{_esc(label)}</div>'
            f'<div class="kpi-sub">{_esc(sub)}</div></div>')


def build_html(data, district_filter=None):
    imm = data["immunization"]
    drugs = data["drug_stock"]
    surv = data["surveillance"]

    if district_filter:
        imm = [r for r in imm if r["district"] == district_filter]
        drugs = [r for r in drugs if r["district"] == district_filter]
        surv = [r for r in surv if r["district"] == district_filter]

    cov = coverage_by_district(imm)
    overall_cov = round(sum(int(r["achieved"]) for r in imm) /
                        max(sum(int(r["target"]) for r in imm), 1) * 100, 1)
    alerts = drug_reorder_alerts(drugs)
    n_reorder = sum(1 for a in alerts if a["status"] in ("REORDER", "CRITICAL"))
    n_critical = sum(1 for a in alerts if a["status"] == "CRITICAL")
    total_cases = sum(int(r["cases"]) for r in surv)
    districts = sorted({r["district"] for r in data["immunization"]})
    series, weeks = surveillance_series(surv)

    generated = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    scope = district_filter or "All districts"

    kpis = "".join([
        _kpi_card("Overall immunization", f"{overall_cov:g}%",
                  f"target {COVERAGE_TARGET:g}%"),
        _kpi_card("Drugs needing reorder", str(n_reorder),
                  f"{n_critical} critical"),
        _kpi_card("Surveillance cases (8 wk)", str(total_cases),
                  f"{len(series)} disease streams"),
        _kpi_card("Districts in view", str(len(cov)), scope),
    ])

    # drug table
    trows = []
    for a in alerts:
        cls = {"CRITICAL": "crit", "REORDER": "warn", "OK": "ok"}[a["status"]]
        trows.append(
            f'<tr class="{cls}"><td>{_esc(a["drug_name"])}</td>'
            f'<td>{_esc(a["district"])}</td>'
            f'<td class="num">{int(a["stock_on_hand"]):,}</td>'
            f'<td class="num">{int(a["avg_monthly_consumption"]):,}</td>'
            f'<td class="num">{int(a["reorder_level"]):,}</td>'
            f'<td class="num">{a["months_cover"]:g}</td>'
            f'<td><span class="badge {cls}">{a["status"]}</span></td></tr>')
    drug_table = "".join(trows)

    return _TEMPLATE.format(
        generated=generated,
        scope=_esc(scope),
        kpis=kpis,
        bar_chart=svg_bar_chart(cov),
        line_chart=svg_line_chart(series, weeks),
        drug_table=drug_table,
        districts=", ".join(districts),
    )


_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Public Health Dashboard &mdash; Static Report</title>
<style>
  :root {{
    --bg:#f4f6f8; --card:#ffffff; --fg:#1c2733; --muted:#6b7a8d;
    --grid:#c7d0da; --accent:#0b5394;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{ --bg:#0f1620; --card:#182230; --fg:#e6edf3; --muted:#93a1b1;
             --grid:#3a4657; --accent:#4a9eea; }}
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--fg);
    font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif; }}
  header {{ background:var(--accent); color:#fff; padding:20px 28px; }}
  header h1 {{ margin:0; font-size:20px; }}
  header p {{ margin:4px 0 0; opacity:.9; font-size:13px; }}
  main {{ max-width:900px; margin:0 auto; padding:22px 18px 60px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr));
    gap:14px; margin-bottom:26px; }}
  .kpi {{ background:var(--card); border-radius:10px; padding:16px 18px;
    box-shadow:0 1px 3px rgba(0,0,0,.12); }}
  .kpi-val {{ font-size:26px; font-weight:700; color:var(--accent); }}
  .kpi-lbl {{ font-size:13px; margin-top:2px; }}
  .kpi-sub {{ font-size:11px; color:var(--muted); margin-top:2px; }}
  section {{ background:var(--card); border-radius:10px; padding:18px 20px;
    margin-bottom:22px; box-shadow:0 1px 3px rgba(0,0,0,.10); overflow-x:auto; }}
  section h2 {{ margin:0 0 12px; font-size:15px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; min-width:640px; }}
  th,td {{ text-align:left; padding:7px 9px; border-bottom:1px solid var(--grid); }}
  td.num,th.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  tr.crit td {{ background:rgba(192,57,43,.10); }}
  tr.warn td {{ background:rgba(230,126,34,.10); }}
  .badge {{ font-size:11px; padding:2px 8px; border-radius:20px; color:#fff; }}
  .badge.crit {{ background:#c0392b; }}
  .badge.warn {{ background:#e67e22; }}
  .badge.ok {{ background:#27ae60; }}
  .legend {{ display:flex; flex-wrap:wrap; gap:12px; margin-top:8px; font-size:12px; }}
  .lg i {{ display:inline-block; width:11px; height:11px; border-radius:2px;
    margin-right:5px; vertical-align:middle; }}
  footer {{ text-align:center; color:var(--muted); font-size:12px; padding:20px; }}
</style>
</head>
<body>
<header>
  <h1>Public Health Dashboard &mdash; Static Report</h1>
  <p>Scope: {scope} &nbsp;&bull;&nbsp; generated {generated} &nbsp;&bull;&nbsp;
     sample data modelled on MPPHSCL-style MIS feeds</p>
</header>
<main>
  <div class="kpis">{kpis}</div>

  <section>
    <h2>Immunization coverage by district</h2>
    {bar_chart}
  </section>

  <section>
    <h2>Drug stock &amp; reorder alerts</h2>
    <table>
      <thead><tr>
        <th>Drug</th><th>District</th><th class="num">Stock</th>
        <th class="num">Monthly use</th><th class="num">Reorder lvl</th>
        <th class="num">Months cover</th><th>Status</th>
      </tr></thead>
      <tbody>{drug_table}</tbody>
    </table>
  </section>

  <section>
    <h2>Disease surveillance trend (weekly)</h2>
    {line_chart}
  </section>
</main>
<footer>
  Districts available: {districts}<br>
  Built by Arpit Gupta &mdash; Public Health Dashboard (static render).
</footer>
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def generate(out_path, district=None):
    data = load_data()
    doc = build_html(data, district_filter=district)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(doc)
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the static HTML dashboard.")
    ap.add_argument("--out", default=os.path.join("out", "index.html"),
                    help="Output HTML path (default: out/index.html)")
    ap.add_argument("--district", default=None,
                    help="Filter to a single district (e.g. Bhopal)")
    ap.add_argument("--demo", action="store_true",
                    help="Render the full-scope report into out/ and print a summary")
    args = ap.parse_args(argv)

    out_path = args.out
    path = generate(out_path, district=args.district)

    data = load_data()
    imm = data["immunization"]
    if args.district:
        imm = [r for r in imm if r["district"] == args.district]
    cov = coverage_by_district(imm)
    alerts = drug_reorder_alerts(
        [r for r in data["drug_stock"]
         if not args.district or r["district"] == args.district])
    n_reorder = sum(1 for a in alerts if a["status"] in ("REORDER", "CRITICAL"))

    print("Public Health Dashboard - static report generated")
    print("  file            :", os.path.abspath(path))
    print("  districts        :", len(cov))
    print("  drugs to reorder :", n_reorder)
    if args.demo:
        worst = min(cov.items(), key=lambda kv: kv[1]) if cov else ("n/a", 0)
        print("  lowest coverage  : {} ({}%)".format(worst[0], worst[1]))
        print("Open the file in a browser to view KPIs, charts and reorder alerts.")


if __name__ == "__main__":
    main()
