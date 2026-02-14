from __future__ import annotations
import streamlit as st
from core.db import init_db, tx
from core.auth import seed_users_and_org, login, require_login, current_user, current_org
from pages import ui_shared

st.set_page_config(page_title="Église – Finance & Budget", page_icon="💠", layout="wide")

init_db()
with tx() as conn:
    seed_users_and_org(conn)

def login_screen():
    st.title("💠 Église – Finance & Budget")
    st.caption("Connexion sécurisée")
    with st.form("login", clear_on_submit=False):
        email = st.text_input("Email", value=st.session_state.get("_email",""))
        password = st.text_input("Mot de passe", type="password")
        submitted = st.form_submit_button("Se connecter")
    if submitted:
        ok, msg = login(email, password)
        if ok:
            st.session_state["_email"] = email
            st.success("Connexion réussie.")
            st.rerun()
        else:
            st.error(msg)
    st.info("Compte démo: admin@demo.ca / Admin123!")

def shell():
    user = current_user()
    org = current_org()
    ui_shared.topbar(user, org)

    pages = ui_shared.nav_items(user["role"])
    choice = st.sidebar.radio("Navigation", pages, index=0)
    if choice == "Dashboard":
        from pages.dashboard import render; render()
    elif choice == "Transactions / Journal":
        from pages.journal import render; render()
    elif choice == "Dons & Reçus":
        from pages.donations import render; render()
    elif choice == "Dépenses (Factures/Paiements)":
        from pages.expenses import render; render()
    elif choice == "Budget":
        from pages.budget import render; render()
    elif choice == "Banque & Rapprochement":
        from pages.bank import render; render()
    elif choice == "Rapports":
        from pages.reports import render; render()
    elif choice == "Administration":
        from pages.admin import render; render()
    elif choice == "Audit log":
        from pages.audit_log import render; render()
    else:
        st.write("Page inconnue.")

if not current_user():
    login_screen()
else:
    require_login()
    shell()
