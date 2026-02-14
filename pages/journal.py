from __future__ import annotations
import streamlit as st
import pandas as pd
from core.auth import require_perm, current_org
from core.db import tx
from services import journal

def render():
    require_perm("journal.read")
    org = current_org()
    st.title("📘 Transactions / Journal")

    entries = journal.list_entries(org["id"], limit=300)
    df = pd.DataFrame(entries)
    if not df.empty:
        st.dataframe(df[["entry_date","ref","memo","source","status"]], use_container_width=True, hide_index=True)
    else:
        st.info("Aucune écriture pour le moment.")

    st.divider()
    st.subheader("Créer une écriture (brouillon)")
    require_perm("journal.write")

    with tx() as conn:
        accounts = conn.execute("SELECT id, code, name, type FROM Account WHERE org_id=? AND is_active=1 ORDER BY code", (org["id"],)).fetchall()
        funds = conn.execute("SELECT id, name FROM Fund WHERE org_id=? AND is_active=1 ORDER BY name", (org["id"],)).fetchall()
        mins = conn.execute("SELECT id, name FROM Ministry WHERE org_id=? AND active=1 ORDER BY name", (org["id"],)).fetchall()
    acc_map = {f"{a['code']} - {a['name']} ({a['type']})": a["id"] for a in accounts}
    fund_map = {"(Aucun)": None} | {f["name"]: f["id"] for f in funds}
    min_map = {"(Aucun)": None} | {m["name"]: m["id"] for m in mins}

    with st.form("new_je"):
        c1,c2,c3 = st.columns([1,1,2])
        with c1:
            entry_date = st.date_input("Date", value=pd.to_datetime("2026-02-01").date())
        with c2:
            ref = st.text_input("Référence", value="")
        with c3:
            memo = st.text_input("Mémo", value="")

        st.caption("Lignes (au moins 2).")
        n = st.number_input("Nombre de lignes", min_value=2, max_value=10, value=2, step=1)
        lines=[]
        for i in range(int(n)):
            st.markdown(f"**Ligne {i+1}**")
            a = st.selectbox("Compte", list(acc_map.keys()), key=f"acc_{i}")
            f = st.selectbox("Fonds", list(fund_map.keys()), key=f"fund_{i}")
            m = st.selectbox("Ministère", list(min_map.keys()), key=f"min_{i}")
            c1,c2,c3 = st.columns(3)
            with c1:
                debit = st.number_input("Débit", min_value=0.0, value=0.0, step=10.0, key=f"deb_{i}")
            with c2:
                credit = st.number_input("Crédit", min_value=0.0, value=0.0, step=10.0, key=f"cred_{i}")
            with c3:
                desc = st.text_input("Description", value="", key=f"desc_{i}")
            lines.append({"account_id":acc_map[a],"fund_id":fund_map[f],"ministry_id":min_map[m],"debit":debit,"credit":credit,"description":desc})

        do_post = st.checkbox("Poster immédiatement (recommandé)")
        submitted = st.form_submit_button("Enregistrer")
    if submitted:
        try:
            entry_id = journal.create_draft(org["id"], str(entry_date), ref, memo, "manual", lines)
            if do_post:
                require_perm("journal.post")
                journal.post_entry(org["id"], entry_id)
                st.success(f"Écriture postée: {entry_id}")
            else:
                st.success(f"Brouillon créé: {entry_id}")
            st.rerun()
        except Exception as e:
            st.error(str(e))

    st.divider()
    st.subheader("Actions")
    if entries:
        pick = st.selectbox("Choisir une écriture", [f"{e['entry_date']} | {e['ref']} | {e['status']} | {e['id']}" for e in entries])
        entry_id = pick.split("|")[-1].strip()
        c1,c2 = st.columns(2)
        with c1:
            require_perm("journal.post")
            if st.button("Poster l'écriture (si brouillon)"):
                try:
                    journal.post_entry(org["id"], entry_id)
                    st.success("Posté.")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))
        with c2:
            require_perm("journal.reverse")
            if st.button("Renverser l'écriture (si postée)"):
                try:
                    rid = journal.reverse_entry(org["id"], entry_id)
                    st.success(f"Renversée. Écriture inverse: {rid}")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))
