from __future__ import annotations
import streamlit as st
import pandas as pd
from core.auth import require_perm, current_org
from core.db import tx
from pages.ui_shared import select_fund_ministry
from services import reports
from services.io_utils import df_to_excel_bytes, simple_pdf

def render():
    org = current_org()
    require_perm("reports.view")
    st.title("📑 Rapports")
    report = st.selectbox("Rapport", [
        "Balance de vérification (Trial Balance)",
        "Grand livre (General Ledger)",
        "État des résultats (P&L)",
        "Bilan (Balance Sheet)",
        "Liste des dons",
    ])
    with st.expander("Filtres", expanded=True):
        c1,c2 = st.columns(2)
        with c1:
            start = st.date_input("Début", value=pd.to_datetime("2026-01-01").date())
        with c2:
            end = st.date_input("Fin / À date", value=pd.to_datetime("2026-12-31").date())
        fund_id, ministry_id = select_fund_ministry(org["id"], "rep")

    df = pd.DataFrame()
    title = report

    if report.startswith("Balance"):
        df = reports.trial_balance(org["id"], str(start), str(end), fund_id, ministry_id)
    elif report.startswith("Grand"):
        with tx() as conn:
            accounts = conn.execute("SELECT id,code,name FROM Account WHERE org_id=? AND is_active=1 ORDER BY code", (org["id"],)).fetchall()
        acc_map = {f"{a['code']} - {a['name']}": a["id"] for a in accounts}
        acc_name = st.selectbox("Compte", list(acc_map.keys()))
        df = reports.general_ledger(org["id"], acc_map[acc_name], str(start), str(end), fund_id, ministry_id)
    elif report.startswith("État"):
        df = reports.income_statement(org["id"], str(start), str(end), fund_id, ministry_id)
    elif report.startswith("Bilan"):
        df = reports.balance_sheet(org["id"], str(end), fund_id, ministry_id)
    elif report.startswith("Liste des dons"):
        df = reports.donations_report(org["id"], str(start), str(end))

    if df is None or df.empty:
        st.info("Aucune donnée pour ces filtres.")
        return

    st.dataframe(df, use_container_width=True, hide_index=True)

    c1,c2 = st.columns(2)
    with c1:
        require_perm("reports.export")
        st.download_button("Export Excel", df_to_excel_bytes(df, "Rapport"), "rapport.xlsx")
    with c2:
        require_perm("reports.export")
        lines = [ " | ".join([f"{k}={v}" for k,v in row.items()]) for row in df.head(200).to_dict(orient="records")]
        pdf = simple_pdf(title, f"Période {start} à {end}", lines)
        st.download_button("Export PDF", pdf, "rapport.pdf")
