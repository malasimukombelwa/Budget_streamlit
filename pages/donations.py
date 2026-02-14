from __future__ import annotations
import streamlit as st
import pandas as pd
from core.auth import require_perm, current_org
from core.db import tx
from services import donations, audit
from services.io_utils import df_to_excel_bytes, simple_pdf, template_donations

DATA_DIR = "data/files"

def render():
    org = current_org()
    st.title("🎁 Dons & Reçus")

    tab1, tab2, tab3 = st.tabs(["Saisie", "Liste", "Reçus"])
    with tab1:
        require_perm("donations.write")
        st.subheader("Saisir un don")
        with tx() as conn:
            funds = conn.execute("SELECT id,name FROM Fund WHERE org_id=? AND is_active=1 ORDER BY name", (org["id"],)).fetchall()
            mins = conn.execute("SELECT id,name FROM Ministry WHERE org_id=? AND active=1 ORDER BY name", (org["id"],)).fetchall()
            income_accounts = conn.execute("SELECT id,code,name FROM Account WHERE org_id=? AND type='Income' AND is_active=1 ORDER BY code", (org["id"],)).fetchall()
        fund_map = {"(Aucun)": None} | {f["name"]: f["id"] for f in funds}
        min_map = {"(Aucun)": None} | {m["name"]: m["id"] for m in mins}
        inc_map = {"(Par défaut)": None} | {f"{a['code']} - {a['name']}": a["id"] for a in income_accounts}

        with st.form("don_form"):
            c1,c2,c3 = st.columns(3)
            with c1:
                date = st.date_input("Date", value=pd.to_datetime("2026-02-05").date())
            with c2:
                amount = st.number_input("Montant", min_value=0.01, value=50.0, step=10.0)
            with c3:
                method = st.selectbox("Méthode", ["cash","cheque","transfer","card"], format_func=lambda x: {"cash":"Comptant","cheque":"Chèque","transfer":"Virement","card":"Carte"}[x])

            is_anonymous = st.checkbox("Donateur anonyme", value=False)
            donor_name = st.text_input("Nom du donateur", value="" if is_anonymous else "Jean Dupont", disabled=is_anonymous)
            donor_email = st.text_input("Email", value="", disabled=is_anonymous)
            donor_phone = st.text_input("Téléphone", value="", disabled=is_anonymous)
            donor_address = st.text_area("Adresse", value="", disabled=is_anonymous)

            c1,c2,c3 = st.columns(3)
            with c1:
                fund = st.selectbox("Fonds", list(fund_map.keys()))
            with c2:
                ministry = st.selectbox("Ministère/Projet", list(min_map.keys()))
            with c3:
                inc = st.selectbox("Compte revenu", list(inc_map.keys()))

            note = st.text_area("Note", value="")
            submitted = st.form_submit_button("Enregistrer (écriture auto)")
        if submitted:
            try:
                donation_id = donations.create_donation(
                    org_id=org["id"], date=str(date), amount=float(amount), method=method,
                    fund_id=fund_map[fund], ministry_id=min_map[ministry],
                    donor_name=donor_name, donor_email=donor_email, donor_phone=donor_phone, donor_address=donor_address,
                    is_anonymous=is_anonymous, note=note, income_account_id=inc_map[inc]
                )
                st.success(f"Don enregistré: {donation_id} (écriture comptable créée automatiquement).")
            except Exception as e:
                st.error(str(e))

        st.divider()
        require_perm("donations.import")
        st.subheader("Import Excel (template)")
        st.download_button("Télécharger template Donations (Excel)", df_to_excel_bytes(template_donations()), "template_donations.xlsx")
        up = st.file_uploader("Importer un fichier Excel de dons", type=["xlsx"])
        if up:
            df = pd.read_excel(up)
            st.write("Aperçu:", df.head())
            st.info("MVP: import à étendre (validation + commit).")

    with tab2:
        require_perm("donations.read")
        st.subheader("Liste des dons")
        dons = donations.list_donations(org["id"], 300)
        df = pd.DataFrame(dons)
        if df.empty:
            st.info("Aucun don.")
        else:
            st.dataframe(df[["date","donor_name","amount","method","fund_id","ministry_id","journal_entry_id"]], use_container_width=True, hide_index=True)
            st.download_button("Export Excel", df_to_excel_bytes(df), "dons.xlsx")

    with tab3:
        require_perm("donations.read")
        st.subheader("Reçus officiels (PDF)")
        dons = donations.list_donations(org["id"], 300)
        if not dons:
            st.info("Aucun don.")
            return
        pick = st.selectbox("Choisir un don", [f"{d['date']} | {d['donor_name']} | {d['amount']} $ | {d['id']}" for d in dons])
        donation_id = pick.split("|")[-1].strip()
        with tx() as conn:
            r = conn.execute("SELECT * FROM Receipt WHERE org_id=? AND donation_id=?", (org["id"], donation_id)).fetchone()
        if r:
            st.success(f"Reçu existant: {r['receipt_no']} ({r['status']})")
            if r["pdf_path"]:
                st.download_button("Télécharger PDF", open(r["pdf_path"],"rb").read(), file_name=f"{r['receipt_no']}.pdf")
            require_perm("receipts.void")
            if r["status"]=="issued":
                reason = st.text_input("Raison d'annulation", value="Erreur de saisie")
                if st.button("Annuler le reçu"):
                    with tx() as conn:
                        conn.execute("UPDATE Receipt SET status='void', void_reason=? WHERE org_id=? AND donation_id=?", (reason, org["id"], donation_id))
                    audit.log("receipt.void","Receipt",r["id"],{"status":"issued"},{"status":"void","reason":reason})
                    st.success("Reçu annulé.")
                    st.rerun()
        else:
            require_perm("receipts.generate")
            if st.button("Générer le reçu PDF"):
                from services.donations import get_receipt_next, increment_receipt_no
                prefix, next_no = get_receipt_next(org["id"])
                receipt_no = f"{prefix}{next_no:06d}"
                increment_receipt_no(org["id"])

                with tx() as conn:
                    d = conn.execute("""SELECT Donation.*, coalesce(Donor.name,'Anonyme') donor_name, Donor.address donor_address
                                        FROM Donation LEFT JOIN Donor ON Donor.id=Donation.donor_id
                                        WHERE Donation.org_id=? AND Donation.id=?""", (org["id"], donation_id)).fetchone()
                    if not d:
                        st.error("Don introuvable.")
                        return
                lines = [
                    f"Organisation : {org['name']}",
                    f"Reçu no : {receipt_no}",
                    f"Date émission : {str(pd.Timestamp.utcnow().date())}",
                    f"Donateur : {d['donor_name']}",
                    f"Adresse : {d['donor_address'] or ''}",
                    f"Date don : {d['date']}",
                    f"Montant : {float(d['amount']):.2f} $ CAD",
                    f"Méthode : {d['method']}",
                    "Remarque : Merci pour votre soutien.",
                ]
                pdf_bytes = simple_pdf("Reçu officiel de don", "", lines)
                import os
                os.makedirs(DATA_DIR, exist_ok=True)
                pdf_path = f"{DATA_DIR}/{receipt_no}.pdf"
                with open(pdf_path, "wb") as f:
                    f.write(pdf_bytes)

                with tx() as conn:
                    conn.execute("""INSERT INTO Receipt(id,org_id,donation_id,receipt_no,issued_date,status,pdf_path)
                                    VALUES(?,?,?,?,?,'issued',?)""",
                                 (f"rcp_{donation_id[-10:]}", org["id"], donation_id, receipt_no, str(pd.Timestamp.utcnow().date()), pdf_path))
                audit.log("receipt.generate","Receipt",f"rcp_{donation_id[-10:]}",None,{"receipt_no":receipt_no,"donation_id":donation_id})
                st.success(f"Reçu généré: {receipt_no}")
                st.download_button("Télécharger PDF", pdf_bytes, file_name=f"{receipt_no}.pdf")
