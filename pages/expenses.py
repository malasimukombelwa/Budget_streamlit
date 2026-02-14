from __future__ import annotations
import streamlit as st
import pandas as pd
from core.auth import require_perm, current_org
from core.db import tx
from services import bills
from services.io_utils import df_to_excel_bytes

def render():
    org = current_org()
    st.title("🧾 Dépenses (Factures / Paiements)")

    tab1, tab2, tab3 = st.tabs(["Fournisseurs", "Factures", "Paiements"])

    with tab1:
        require_perm("vendors.read")
        st.subheader("Fournisseurs")
        with tx() as conn:
            vendors = conn.execute("SELECT * FROM Vendor WHERE org_id=? ORDER BY name", (org["id"],)).fetchall()
        dfv = pd.DataFrame([dict(v) for v in vendors])
        st.dataframe(dfv[["name","email","phone","address"]], use_container_width=True, hide_index=True) if not dfv.empty else st.info("Aucun fournisseur.")
        require_perm("vendors.write")
        with st.form("vendor_new"):
            name = st.text_input("Nom")
            email = st.text_input("Email")
            phone = st.text_input("Téléphone")
            address = st.text_input("Adresse")
            sub = st.form_submit_button("Ajouter")
        if sub:
            from core.utils import uid
            with tx() as conn:
                conn.execute("INSERT INTO Vendor(id,org_id,name,email,phone,address) VALUES(?,?,?,?,?,?)",
                             (uid("ven_"), org["id"], name, email or None, phone or None, address or None))
            st.success("Fournisseur ajouté.")
            st.rerun()

    with tab2:
        require_perm("bills.read")
        st.subheader("Factures")
        bills_list = bills.list_bills(org["id"], 300)
        dfb = pd.DataFrame(bills_list)
        if dfb.empty:
            st.info("Aucune facture.")
        else:
            st.dataframe(dfb[["bill_date","bill_no","vendor_name","total","status"]], use_container_width=True, hide_index=True)
            st.download_button("Export Excel", df_to_excel_bytes(dfb), "factures.xlsx")
        st.divider()
        require_perm("bills.write")
        st.subheader("Créer une facture")
        with tx() as conn:
            vendors = conn.execute("SELECT id,name FROM Vendor WHERE org_id=? ORDER BY name", (org["id"],)).fetchall()
            funds = conn.execute("SELECT id,name FROM Fund WHERE org_id=? AND is_active=1 ORDER BY name", (org["id"],)).fetchall()
            mins = conn.execute("SELECT id,name FROM Ministry WHERE org_id=? AND active=1 ORDER BY name", (org["id"],)).fetchall()
            exp_accounts = conn.execute("SELECT id,code,name FROM Account WHERE org_id=? AND type='Expense' ORDER BY code", (org["id"],)).fetchall()
        ven_map = {v["name"]: v["id"] for v in vendors}
        fund_map = {"(Aucun)": None} | {f["name"]: f["id"] for f in funds}
        min_map = {"(Aucun)": None} | {m["name"]: m["id"] for m in mins}
        exp_map = {"(Par défaut)": None} | {f"{a['code']} - {a['name']}": a["id"] for a in exp_accounts}

        with st.form("bill_new"):
            c1,c2,c3 = st.columns(3)
            with c1:
                vendor = st.selectbox("Fournisseur", list(ven_map.keys())) if ven_map else None
            with c2:
                bill_no = st.text_input("No facture", value="INV-001")
            with c3:
                total = st.number_input("Total", min_value=0.01, value=120.00, step=10.0)
            c1,c2,c3 = st.columns(3)
            with c1:
                bill_date = st.date_input("Date facture", value=pd.to_datetime("2026-02-10").date())
            with c2:
                due_date = st.date_input("Échéance (optionnel)", value=pd.to_datetime("2026-03-10").date())
            with c3:
                exp_acc = st.selectbox("Compte de dépense", list(exp_map.keys()))
            fund = st.selectbox("Fonds", list(fund_map.keys()))
            ministry = st.selectbox("Ministère/Projet", list(min_map.keys()))
            submit = st.form_submit_button("Créer")
        if submit:
            if not vendor:
                st.error("Ajoutez d'abord un fournisseur.")
            else:
                bid = bills.create_bill(org["id"], ven_map[vendor], bill_no, str(bill_date), str(due_date), float(total),
                                        fund_map[fund], min_map[ministry], None)
                st.success(f"Facture créée: {bid}")
                st.rerun()

        if bills_list:
            st.divider()
            pick = st.selectbox("Choisir une facture", [f"{b['bill_no']} | {b['vendor_name']} | {b['status']} | {b['id']}" for b in bills_list])
            bill_id = pick.split("|")[-1].strip()
            c1,c2,c3 = st.columns(3)
            with c1:
                if st.button("Soumettre (submitted)"):
                    try:
                        bills.submit_bill(org["id"], bill_id)
                        st.success("Soumise.")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
            with c2:
                require_perm("bills.approve")
                if st.button("Approuver (génère écriture)"):
                    try:
                        bills.approve_bill(org["id"], bill_id, exp_map[exp_acc])
                        st.success("Approuvée.")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
            with c3:
                st.caption("Paiement dans l'onglet Paiements.")

    with tab3:
        require_perm("bills.read")
        st.subheader("Paiements")
        with tx() as conn:
            pays = conn.execute("""
              SELECT p.*, v.name vendor_name, b.bill_no
              FROM Payment p
              LEFT JOIN Vendor v ON v.id=p.vendor_id
              LEFT JOIN Bill b ON b.id=p.bill_id
              WHERE p.org_id=?
              ORDER BY p.date DESC
              LIMIT 300
            """,(org["id"],)).fetchall()
        dfp = pd.DataFrame([dict(r) for r in pays])
        if dfp.empty:
            st.info("Aucun paiement.")
        else:
            st.dataframe(dfp[["date","amount","method","vendor_name","bill_no","reference"]], use_container_width=True, hide_index=True)
            st.download_button("Export Excel", df_to_excel_bytes(dfp), "paiements.xlsx")

        st.divider()
        require_perm("bills.pay")
        st.subheader("Payer une facture approuvée")
        with tx() as conn:
            bills_approved = conn.execute("""
              SELECT b.id, b.bill_no, b.total, v.name vendor_name
              FROM Bill b JOIN Vendor v ON v.id=b.vendor_id
              WHERE b.org_id=? AND b.status='approved'
              ORDER BY b.bill_date DESC
            """,(org["id"],)).fetchall()
            bas = conn.execute("SELECT id,name FROM BankAccount WHERE org_id=? AND is_active=1 ORDER BY name", (org["id"],)).fetchall()
        if not bills_approved:
            st.info("Aucune facture approuvée à payer.")
            return
        bill_opts = {f"{b['bill_no']} | {b['vendor_name']} | {b['total']} $": b["id"] for b in bills_approved}
        ba_opts = {b["name"]: b["id"] for b in bas} if bas else {}
        with st.form("pay_bill"):
            bsel = st.selectbox("Facture", list(bill_opts.keys()))
            date = st.date_input("Date paiement", value=pd.to_datetime("2026-02-12").date())
            amount = st.number_input("Montant", min_value=0.01, value=float([b for b in bills_approved if b["id"]==bill_opts[bsel]][0]["total"]), step=10.0)
            method = st.text_input("Méthode", value="Virement")
            bank = st.selectbox("Compte bancaire", list(ba_opts.keys()))
            reference = st.text_input("Référence", value="")
            sub = st.form_submit_button("Payer (écriture auto)")
        if sub:
            try:
                bills.pay_bill(org["id"], bill_opts[bsel], ba_opts[bank], str(date), float(amount), method, reference or None)
                st.success("Paiement enregistré.")
                st.rerun()
            except Exception as e:
                st.error(str(e))
