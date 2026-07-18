"""Public Health Dashboard - Streamlit front end.

Interactive dashboard over bundled sample public-health CSVs (immunization
coverage, drug-stock levels with reorder alerts, disease-surveillance trends).

Run:
    pip install -r requirements.txt
    streamlit run app.py

If you cannot run a Streamlit server, use the standard-library static
renderer instead:
    python generate_static_report.py --demo
"""

from __future__ import annotations

import os

import pandas as pd
import plotly.express as px
import streamlit as st

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
COVERAGE_TARGET = 90.0


@st.cache_data
def load_data():
    imm = pd.read_csv(os.path.join(DATA_DIR, "immunization_coverage.csv"))
    drugs = pd.read_csv(os.path.join(DATA_DIR, "drug_stock.csv"))
    surv = pd.read_csv(os.path.join(DATA_DIR, "disease_surveillance.csv"))
    return imm, drugs, surv


def drug_status(row):
    if row["stock_on_hand"] <= row["reorder_level"] * 0.5:
        return "CRITICAL"
    if row["stock_on_hand"] <= row["reorder_level"]:
        return "REORDER"
    return "OK"


def main():
    st.set_page_config(page_title="Public Health Dashboard",
                       page_icon="+", layout="wide")
    imm, drugs, surv = load_data()

    st.title("Public Health Dashboard")
    st.caption("Sample MIS feeds modelled on MPPHSCL-style public-health data "
               "(immunization, drug stock, disease surveillance).")

    # ---- Sidebar filters ------------------------------------------------- #
    districts = sorted(imm["district"].unique())
    with st.sidebar:
        st.header("Filters")
        chosen = st.multiselect("Districts", districts, default=districts)
        vaccines = sorted(imm["vaccine"].unique())
        chosen_vax = st.multiselect("Vaccines", vaccines, default=vaccines)

    if chosen:
        imm = imm[imm["district"].isin(chosen)]
        drugs = drugs[drugs["district"].isin(chosen)]
        surv = surv[surv["district"].isin(chosen)]
    if chosen_vax:
        imm = imm[imm["vaccine"].isin(chosen_vax)]

    drugs = drugs.copy()
    drugs["status"] = drugs.apply(drug_status, axis=1)
    drugs["months_cover"] = (drugs["stock_on_hand"] /
                             drugs["avg_monthly_consumption"]).round(1)

    # ---- KPI row --------------------------------------------------------- #
    overall = 100.0 * imm["achieved"].sum() / max(imm["target"].sum(), 1)
    n_reorder = int((drugs["status"] != "OK").sum())
    n_critical = int((drugs["status"] == "CRITICAL").sum())
    total_cases = int(surv["cases"].sum())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Overall immunization", f"{overall:.1f}%",
              f"target {COVERAGE_TARGET:g}%")
    c2.metric("Drugs needing reorder", n_reorder, f"{n_critical} critical",
              delta_color="inverse")
    c3.metric("Surveillance cases", f"{total_cases:,}")
    c4.metric("Districts in view", imm["district"].nunique())

    # ---- Immunization coverage ------------------------------------------- #
    st.subheader("Immunization coverage by district")
    cov = (imm.groupby("district")[["achieved", "target"]].sum()
           .assign(coverage=lambda d: 100 * d["achieved"] / d["target"])
           .reset_index().sort_values("coverage"))
    fig = px.bar(cov, x="coverage", y="district", orientation="h",
                 text=cov["coverage"].round(1),
                 color="coverage", color_continuous_scale="RdYlGn",
                 range_color=(60, 100), labels={"coverage": "Coverage %"})
    fig.add_vline(x=COVERAGE_TARGET, line_dash="dash", line_color="red")
    fig.update_layout(height=380, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

    # ---- Drug stock ------------------------------------------------------ #
    st.subheader("Drug stock & reorder alerts")
    alert_view = drugs.sort_values(
        ["status", "months_cover"],
        key=lambda s: s.map({"CRITICAL": 0, "REORDER": 1, "OK": 2}).fillna(s))

    def _highlight(row):
        colour = {"CRITICAL": "background-color:#f8d7da",
                  "REORDER": "background-color:#fff3cd"}.get(row["status"], "")
        return [colour] * len(row)

    st.dataframe(
        alert_view[["drug_name", "district", "stock_on_hand",
                    "avg_monthly_consumption", "reorder_level",
                    "months_cover", "status"]]
        .style.apply(_highlight, axis=1),
        use_container_width=True, hide_index=True)

    # ---- Surveillance ---------------------------------------------------- #
    st.subheader("Disease surveillance trend")
    surv = surv.copy()
    surv["stream"] = surv["district"] + " - " + surv["disease"]
    fig2 = px.line(surv.sort_values("week_ending"), x="week_ending",
                   y="cases", color="stream", markers=True,
                   labels={"week_ending": "Week ending", "cases": "Cases"})
    fig2.update_layout(height=400, legend_title_text="District - Disease")
    st.plotly_chart(fig2, use_container_width=True)

    st.caption("Built by Arpit Gupta - Public Health Dashboard.")


if __name__ == "__main__":
    main()
