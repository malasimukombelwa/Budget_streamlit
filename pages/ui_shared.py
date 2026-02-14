from __future__ import annotations
import streamlit as st
from core.auth import has_perm
from core.db import tx

def topbar(user: dict, org: dict):
    st.sidebar.markdown(f"### {org['name']}")
    st.sidebar.caption(f"Connecté: **{user['name']}**  \nRôle: **{user['role']}**")
    if st.sidebar.button("Se déconnecter"):
        from core.auth import logout
        logout()
        st.rerun()

def nav_items(role: str):
    items = ["Dashboard"]
    if has_perm("journal.read"):
        items.append("Transactions / Journal")
    if has_perm("donations.read"):
        items.append("Dons & Reçus")
    if has_perm("bills.read"):
        items.append("Dépenses (Factures/Paiements)")
    if has_perm("budget.read"):
        items.append("Budget")
    if has_perm("bank.read"):
        items.append("Banque & Rapprochement")
    if has_perm("reports.view"):
        items.append("Rapports")
    if has_perm("admin.manage") or role=="Administrateur":
        items.append("Administration")
    if has_perm("audit.view"):
        items.append("Audit log")
    return items

def select_fund_ministry(org_id: str, key_prefix: str="flt"):
    with tx() as conn:
        funds = conn.execute("SELECT id,name FROM Fund WHERE org_id=? AND is_active=1 ORDER BY name", (org_id,)).fetchall()
        mins = conn.execute("SELECT id,name FROM Ministry WHERE org_id=? AND active=1 ORDER BY name", (org_id,)).fetchall()
    fund_opts = {"(Tous)": None} | {r["name"]: r["id"] for r in funds}
    min_opts = {"(Tous)": None} | {r["name"]: r["id"] for r in mins}
    c1,c2 = st.columns(2)
    with c1:
        fund_name = st.selectbox("Fonds", list(fund_opts.keys()), key=f"{key_prefix}_fund")
    with c2:
        min_name = st.selectbox("Ministère/Projet", list(min_opts.keys()), key=f"{key_prefix}_min")
    return fund_opts[fund_name], min_opts[min_name]
