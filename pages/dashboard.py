from __future__ import annotations
import streamlit as st
import pandas as pd
from core.auth import require_perm, current_org
from core.db import tx
from core.utils import money
from pages.ui_shared import select_fund_ministry

def render():
    require_perm("dashboard.view")
    org = current_org()
    st.title("📊 Tableau de bord")

    with st.expander("Filtres", expanded=False):
        col1,col2 = st.columns(2)
        with col1:
            start = st.date_input("Début", value=pd.to_datetime("2026-01-01").date())
        with col2:
            end = st.date_input("Fin", value=pd.to_datetime("2026-12-31").date())
        fund_id, ministry_id = select_fund_ministry(org["id"], "dash")

    start_s = str(start); end_s = str(end)

    with tx() as conn:
        bank_rows = conn.execute("""
          SELECT ba.name, ba.opening_balance,
                 (SELECT COALESCE(SUM(jl.debit - jl.credit),0)
                  FROM JournalLine jl
                  JOIN JournalEntry je ON je.id = jl.entry_id
                  WHERE je.org_id=? AND je.status='posted' AND jl.account_id = ba.gl_account_id
                        AND je.entry_date <= ?) AS movement
          FROM BankAccount ba
          WHERE ba.org_id=? AND ba.is_active=1
          ORDER BY ba.name
        """,(org["id"], end_s, org["id"])).fetchall()

        month_start = end_s[:8] + "01"
        inc = conn.execute("""
          SELECT COALESCE(SUM(jl.credit - jl.debit),0) v
          FROM JournalLine jl
          JOIN JournalEntry je ON je.id=jl.entry_id
          JOIN Account a ON a.id=jl.account_id
          WHERE je.org_id=? AND je.status='posted'
                AND a.type='Income'
                AND je.entry_date BETWEEN ? AND ?
                AND (? IS NULL OR jl.fund_id=?)
                AND (? IS NULL OR jl.ministry_id=?)
        """,(org["id"], month_start, end_s, fund_id, fund_id, ministry_id, ministry_id)).fetchone()["v"]

        exp = conn.execute("""
          SELECT COALESCE(SUM(jl.debit - jl.credit),0) v
          FROM JournalLine jl
          JOIN JournalEntry je ON je.id=jl.entry_id
          JOIN Account a ON a.id=jl.account_id
          WHERE je.org_id=? AND je.status='posted'
                AND a.type='Expense'
                AND je.entry_date BETWEEN ? AND ?
                AND (? IS NULL OR jl.fund_id=?)
                AND (? IS NULL OR jl.ministry_id=?)
        """,(org["id"], month_start, end_s, fund_id, fund_id, ministry_id, ministry_id)).fetchone()["v"]

        ytd_inc = conn.execute("""
          SELECT COALESCE(SUM(jl.credit - jl.debit),0) v
          FROM JournalLine jl
          JOIN JournalEntry je ON je.id=jl.entry_id
          JOIN Account a ON a.id=jl.account_id
          WHERE je.org_id=? AND je.status='posted'
                AND a.type='Income'
                AND je.entry_date BETWEEN ? AND ?
                AND (? IS NULL OR jl.fund_id=?)
                AND (? IS NULL OR jl.ministry_id=?)
        """,(org["id"], start_s, end_s, fund_id, fund_id, ministry_id, ministry_id)).fetchone()["v"]

        ytd_exp = conn.execute("""
          SELECT COALESCE(SUM(jl.debit - jl.credit),0) v
          FROM JournalLine jl
          JOIN JournalEntry je ON je.id=jl.entry_id
          JOIN Account a ON a.id=jl.account_id
          WHERE je.org_id=? AND je.status='posted'
                AND a.type='Expense'
                AND je.entry_date BETWEEN ? AND ?
                AND (? IS NULL OR jl.fund_id=?)
                AND (? IS NULL OR jl.ministry_id=?)
        """,(org["id"], start_s, end_s, fund_id, fund_id, ministry_id, ministry_id)).fetchone()["v"]

        overdue = conn.execute("""
          SELECT COUNT(*) c
          FROM Bill
          WHERE org_id=? AND status IN ('submitted','approved')
            AND due_date IS NOT NULL AND due_date < ?
        """,(org["id"], end_s)).fetchone()["c"]

    k1,k2,k3,k4 = st.columns(4)
    total_bank = sum(money(r["opening_balance"] + r["movement"]) for r in bank_rows)
    k1.metric("Solde banque (à date)", f"{total_bank:,.2f} $")
    k2.metric("Recettes (mois)", f"{money(inc):,.2f} $")
    k3.metric("Dépenses (mois)", f"{money(exp):,.2f} $")
    k4.metric("Surplus/Déficit YTD", f"{money(ytd_inc - ytd_exp):,.2f} $")

    st.subheader("Comptes bancaires")
    dfb = pd.DataFrame([{"Compte": r["name"], "Solde": money(r["opening_balance"] + r["movement"])} for r in bank_rows])
    st.dataframe(dfb, use_container_width=True, hide_index=True)

    st.subheader("Alertes")
    st.warning(f"Factures en retard: **{overdue}**") if overdue else st.success("Aucune facture en retard détectée.")
