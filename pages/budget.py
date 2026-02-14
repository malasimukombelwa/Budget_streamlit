from __future__ import annotations
import streamlit as st
import pandas as pd
from core.auth import require_perm, current_org
from core.db import tx
from services import budget as bud
from services.io_utils import df_to_excel_bytes, template_budgetlines

def render():
    org = current_org()
    st.title("🗓️ Budget")

    require_perm("budget.read")
    budgets = bud.list_budgets(org["id"])
    if budgets:
        dfb = pd.DataFrame(budgets)
        st.dataframe(dfb[["year","status"]], use_container_width=True, hide_index=True)
    else:
        st.info("Aucun budget. Créez-en un.")

    st.divider()
    require_perm("budget.write")
    with st.form("create_budget"):
        year = st.number_input("Année", min_value=2000, max_value=2100, value=2026, step=1)
        sub = st.form_submit_button("Créer budget")
    if sub:
        bid = bud.create_budget(org["id"], int(year))
        st.success(f"Budget créé: {bid}")
        st.rerun()

    if not budgets:
        return
    current = st.selectbox("Budget sélectionné", [f"{b['year']} | {b['status']} | {b['id']}" for b in budgets])
    budget_id = current.split("|")[-1].strip()

    st.subheader("Lignes budgétaires")
    with tx() as conn:
        accounts = conn.execute("SELECT id,code,name,type FROM Account WHERE org_id=? AND type IN ('Income','Expense') ORDER BY code", (org["id"],)).fetchall()
        funds = conn.execute("SELECT id,name FROM Fund WHERE org_id=? AND is_active=1 ORDER BY name", (org["id"],)).fetchall()
        mins = conn.execute("SELECT id,name FROM Ministry WHERE org_id=? AND active=1 ORDER BY name", (org["id"],)).fetchall()
    acc_map = {f"{a['code']} - {a['name']} ({a['type']})": a["id"] for a in accounts}
    fund_map = {"(Aucun)": None} | {f["name"]: f["id"] for f in funds}
    min_map = {"(Aucun)": None} | {m["name"]: m["id"] for m in mins}

    with st.form("upsert_bl"):
        a = st.selectbox("Compte", list(acc_map.keys()))
        fund = st.selectbox("Fonds", list(fund_map.keys()))
        ministry = st.selectbox("Ministère/Projet", list(min_map.keys()))
        month = st.number_input("Mois", 1, 12, 1)
        planned = st.number_input("Montant planifié", value=200.0, step=10.0)
        sub = st.form_submit_button("Enregistrer ligne")
    if sub:
        try:
            bud.upsert_line(org["id"], budget_id, acc_map[a], fund_map[fund], min_map[ministry], int(month), float(planned))
            st.success("Ligne enregistrée.")
        except Exception as e:
            st.error(str(e))

    st.divider()
    c1,c2 = st.columns(2)
    with c1:
        require_perm("budget.approve")
        if st.button("Approuver"):
            try:
                bud.set_status(org["id"], budget_id, "approved")
                st.success("Budget approuvé.")
                st.rerun()
            except Exception as e:
                st.error(str(e))
    with c2:
        require_perm("budget.lock")
        if st.button("Verrouiller"):
            try:
                bud.set_status(org["id"], budget_id, "locked")
                st.success("Budget verrouillé.")
                st.rerun()
            except Exception as e:
                st.error(str(e))

    st.download_button("Template BudgetLines (Excel)", df_to_excel_bytes(template_budgetlines()), "template_budgetlines.xlsx")

    st.subheader("Budget vs Réel (période)")
    start = st.date_input("Début période", value=pd.to_datetime("2026-01-01").date(), key="bva_s")
    end = st.date_input("Fin période", value=pd.to_datetime("2026-12-31").date(), key="bva_e")
    out = bud.budget_vs_actual(org["id"], budget_id, str(start), str(end))
    if out.empty:
        st.info("Aucune donnée.")
    else:
        st.dataframe(out, use_container_width=True, hide_index=True)
        require_perm("reports.export")
        st.download_button("Export Excel", df_to_excel_bytes(out), "budget_vs_reel.xlsx")
