from __future__ import annotations
import streamlit as st
import pandas as pd
from core.auth import require_perm, current_org
from services import bank
from services.io_utils import simple_pdf

def render():
    org = current_org()
    st.title("🏦 Banque & Rapprochement")
    require_perm("bank.read")

    bas = bank.list_bank_accounts(org["id"])
    if not bas:
        st.info("Aucun compte bancaire. Configurez-en un dans Administration.")
        return
    ba_map = {f"{b['name']} ({b['gl_code']})": b["id"] for b in bas}
    ba_name = st.selectbox("Compte bancaire", list(ba_map.keys()))
    bank_account_id = ba_map[ba_name]

    tab1, tab2 = st.tabs(["Import relevé", "Rapprochement"])

    with tab1:
        require_perm("bank.import")
        st.subheader("Importer un relevé CSV")
        st.caption("Colonnes attendues: date, description, amount (amount négatif = sortie).")
        up = st.file_uploader("CSV", type=["csv"])
        if up:
            df = pd.read_csv(up)
            st.write("Aperçu:", df.head())
            if st.button("Importer"):
                try:
                    bank.import_statement_csv(org["id"], bank_account_id, df)
                    st.success("Relevé importé.")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))

    with tab2:
        require_perm("reconciliation.run")
        st.subheader("Rapprochement")
        c1,c2,c3 = st.columns(3)
        with c1:
            start = st.date_input("Début", value=pd.to_datetime("2026-01-01").date())
        with c2:
            end = st.date_input("Fin", value=pd.to_datetime("2026-12-31").date())
        with c3:
            only_unrec = st.checkbox("Afficher seulement non rapprochées", value=True)
        lines = bank.list_statement_lines(org["id"], bank_account_id, str(start), str(end), only_unrec)
        df = pd.DataFrame(lines)
        if df.empty:
            st.info("Aucune ligne.")
            return
        st.dataframe(df[["date","description","amount","matched_journal_entry_id","reconciled","id"]], use_container_width=True, hide_index=True)

        st.divider()
        st.subheader("Marquer une ligne comme rapprochée")
        pick = st.selectbox("Ligne", [f"{r['date']} | {r['description'][:30]} | {r['amount']} | {r['id']}" for r in lines])
        line_id = pick.split("|")[-1].strip()
        if st.button("Marquer rapprochée"):
            try:
                bank.mark_reconciled(org["id"], line_id, True)
                st.success("OK.")
                st.rerun()
            except Exception as e:
                st.error(str(e))

        st.divider()
        st.subheader("État de rapprochement (PDF)")
        if st.button("Générer PDF"):
            rows = bank.list_statement_lines(org["id"], bank_account_id, str(start), str(end), only_unreconciled=False)
            reconciled = [r for r in rows if r["reconciled"]==1]
            unreconciled = [r for r in rows if r["reconciled"]==0]
            lines_txt = ["Rapprochées:"] + [f"- {r['date']} | {r['description']} | {r['amount']}" for r in reconciled] + ["", "Non rapprochées:"] + [f"- {r['date']} | {r['description']} | {r['amount']}" for r in unreconciled]
            pdf = simple_pdf("État de rapprochement bancaire", f"Période {start} à {end}", lines_txt)
            require_perm("reports.export")
            st.download_button("Télécharger PDF", pdf, "etat_rapprochement.pdf")
