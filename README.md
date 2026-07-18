# Public Health Dashboard

**An interactive Streamlit dashboard over public-health MIS feeds — immunization coverage, drug-stock reorder alerts, and disease-surveillance trends — with a zero-dependency static HTML renderer for offline review.**

## Why this project

As a Data Analyst / Data Engineer at **MPPHSCL** (Madhya Pradesh Public Health Services Corporation, a Govt of MP PSU), I build core-Python pipelines that ingest, clean, validate and transform public-health data into MIS reports. This project distills that day-to-day work into a small, credible dashboard: it takes the same three feeds a district health officer actually watches — how many children were immunized, whether essential drugs are about to stock out, and whether a disease is trending up — and turns them into KPIs and charts.

Because a Streamlit app needs a running server (awkward to review from a repo), the project ships a **standard-library static report generator** that renders the identical KPIs and charts into one self-contained HTML file. Reviewers can see the output without installing or running anything.

## Features

- **Three bundled sample feeds** modelled on real MIS structures: immunization coverage by district/vaccine, drug-stock levels, and weekly disease surveillance.
- **KPIs**: overall immunization coverage vs target, count of drugs needing reorder (with a critical sub-count), total surveillance caseload, districts in view.
- **Immunization chart**: weighted coverage per district with a 90% target guide line, colour-graded green / amber / red.
- **Reorder engine**: classifies every drug line as `OK` / `REORDER` / `CRITICAL` from stock-on-hand vs reorder level, computes months-of-cover, and sorts the worst to the top.
- **Surveillance trends**: multi-series weekly line chart per district-disease stream.
- **Interactive filters** (district, vaccine) in the Streamlit app.
- **Static renderer** (`generate_static_report.py`) — pure stdlib (`csv` + hand-built SVG), no pandas/plotly/streamlit needed — writes a themeable, self-contained `out/index.html`.

## Tech stack

- **App:** Python, Streamlit, pandas, Plotly.
- **Static renderer:** Python standard library only (`csv`, `argparse`, hand-built inline SVG + HTML).
- Data: bundled CSV files under `data/`.

## Installation

```bash
# Clone, then from the repo root:
pip install -r requirements.txt
```

The static renderer needs **no** installation — it uses only the standard library.

## Usage

### Quick, server-free demo (recommended for review)

```bash
python generate_static_report.py --demo
```

Expected output:

```
Public Health Dashboard - static report generated
  file            : .../public-health-dashboard/out/index.html
  districts        : 8
  drugs to reorder : 10
  lowest coverage  : Rewa (80.1%)
Open the file in a browser to view KPIs, charts and reorder alerts.
```

Open `out/index.html` in any browser to see the KPI cards, coverage bar chart, reorder-alert table and surveillance trend lines. Filter to one district:

```bash
python generate_static_report.py --district Bhopal --out out/bhopal.html
```

### Full interactive app

```bash
streamlit run app.py
```

Then open the URL Streamlit prints (default `http://localhost:8501`) and use the sidebar filters.

## Project structure

```
public-health-dashboard/
├── app.py                      # Streamlit interactive dashboard
├── generate_static_report.py   # Stdlib static HTML renderer (--demo)
├── requirements.txt
├── data/
│   ├── immunization_coverage.csv
│   ├── drug_stock.csv
│   └── disease_surveillance.csv
├── out/                        # Generated HTML (git-ignored)
├── README.md
├── LICENSE
└── .gitignore
```

## Disclaimer

This is an **educational portfolio project**. All bundled data is synthetic sample data created to resemble public-health MIS structures; it does not represent any real patient, facility, or government dataset. Not for clinical or operational decision-making.

---

Built by **Arpit Gupta** — [LinkedIn](https://linkedin.com/in/arpit-gupta-060b302a7/) · [GitHub](https://github.com/arpitgupta369)
