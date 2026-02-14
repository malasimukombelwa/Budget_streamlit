from __future__ import annotations
import streamlit as st
import pandas as pd
from core.auth import require_perm, current_org
from core.db import tx
from core.utils import uid
from services.io_utils import df_to_excel_bytes

def render():
    org = current_org()
    require_perm("admin.manage")
    st.title("⚙️ Administration")

    tab1, tab2, tab3 = st.tabs(["Plan comptable", "Fonds", "Ministères"])
    with tab1:
        st.subheader("Plan comptable")
        with tx() as conn:
            rows = conn.execute("SELECT code,name,type,is_active FROM Account WHERE org_id=? ORDER BY code", (org["id"],)).fetchall()
        df = pd.DataFrame([dict(r) for r in rows])
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Export Excel", df_to_excel_bytes(df), "plan_comptable.xlsx")

        with st.form("acc_new"):
            code = st.text_input("Code")
            name = st.text_input("Nom")
            typ = st.selectbox("Type", ["Asset","Liability","Equity","Income","Expense"])
            sub = st.form_submit_button("Ajouter")
        if sub:
            with tx() as conn:
                conn.execute("INSERT INTO Account(id,org_id,code,name,type,is_active) VALUES(?,?,?,?,?,1)",
                             (uid("acc_"), org["id"], code, name, typ))
            st.success("Compte ajouté.")
            st.rerun()

    with tab2:
        st.subheader("Fonds")
        with tx() as conn:
            rows = conn.execute("SELECT name,type,notes,is_active FROM Fund WHERE org_id=? ORDER BY name", (org["id"],)).fetchall()
        df = pd.DataFrame([dict(r) for r in rows])
        st.dataframe(df, use_container_width=True, hide_index=True)
        with st.form("fund_new"):
            name = st.text_input("Nom fonds")
            typ = st.selectbox("Type fonds", ["unrestricted","restricted"])
            notes = st.text_input("Notes")
            sub = st.form_submit_button("Ajouter")
        if sub:
            with tx() as conn:
                conn.execute("INSERT INTO Fund(id,org_id,name,type,notes,is_active) VALUES(?,?,?,?,?,1)",
                             (uid("fund_"), org["id"], name, typ, notes))
            st.success("Fonds ajouté.")
            st.rerun()

    with tab3:
        st.subheader("Ministères / Projets")
        with tx() as conn:
            rows = conn.execute("SELECT name,active FROM Ministry WHERE org_id=? ORDER BY name", (org["id"],)).fetchall()
        df = pd.DataFrame([dict(r) for r in rows])
        st.dataframe(df, use_container_width=True, hide_index=True)
        with st.form("min_new"):
            name = st.text_input("Nom ministère")
            sub = st.form_submit_button("Ajouter")
        if sub:
            with tx() as conn:
                conn.execute("INSERT INTO Ministry(id,org_id,name,active) VALUES(?,?,?,1)",
                             (uid("min_"), org["id"], name))
            st.success("Ministère ajouté.")
            st.rerun()
