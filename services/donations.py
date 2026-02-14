from __future__ import annotations
from core.db import tx
from core.utils import uid, money
from services import journal
from services import audit
import streamlit as st

def list_donations(org_id: str, limit: int = 200):
    with tx() as conn:
        rows = conn.execute("""
            SELECT d.*, coalesce(dr.name, 'Anonyme') AS donor_name
            FROM Donation d
            LEFT JOIN Donor dr ON dr.id = d.donor_id
            WHERE d.org_id=?
            ORDER BY d.date DESC
            LIMIT ?
        """, (org_id, limit)).fetchall()
        return [dict(r) for r in rows]

def upsert_donor(org_id: str, name: str, email: str|None, phone: str|None, address: str|None, is_anonymous: bool):
    if is_anonymous:
        return None
    with tx() as conn:
        donor = None
        if email:
            donor = conn.execute("SELECT * FROM Donor WHERE org_id=? AND lower(email)=lower(?) LIMIT 1", (org_id, email)).fetchone()
        if not donor:
            donor = conn.execute("SELECT * FROM Donor WHERE org_id=? AND name=? LIMIT 1", (org_id, name)).fetchone()
        if donor:
            conn.execute("""UPDATE Donor SET name=?, email=?, phone=?, address=?, is_anonymous=0 WHERE id=?""",
                         (name, email, phone, address, donor["id"]))
            return donor["id"]
        donor_id = uid("don_")
        conn.execute("""INSERT INTO Donor(id,org_id,name,email,phone,address,is_anonymous)
                        VALUES(?,?,?,?,?,?,0)""", (donor_id, org_id, name, email, phone, address))
        return donor_id

def create_donation(org_id: str, date: str, amount: float, method: str, fund_id: str|None, ministry_id: str|None,
                    donor_name: str|None, donor_email: str|None, donor_phone: str|None, donor_address: str|None,
                    is_anonymous: bool, note: str|None, income_account_id: str|None):
    user = st.session_state["user"]
    donor_id = upsert_donor(org_id, donor_name or "Anonyme", donor_email, donor_phone, donor_address, is_anonymous)

    with tx() as conn:
        s = conn.execute("SELECT * FROM Settings WHERE org_id=?", (org_id,)).fetchone()
        if not s:
            raise ValueError("Paramètres comptables manquants (Settings).")
        bank_acc = {"cash": s["cash_account_id"], "cheque": s["cheque_account_id"], "transfer": s["transfer_account_id"], "card": s["card_account_id"]}.get(method)
        income_acc = income_account_id or s["default_donation_income_account_id"]
        if not bank_acc or not income_acc:
            raise ValueError("Mapping comptable des dons incomplet.")

    donation_id = uid("donat_")
    with tx() as conn:
        conn.execute("""INSERT INTO Donation(id,org_id,donor_id,date,amount,method,fund_id,ministry_id,campaign,note,created_by)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                     (donation_id, org_id, donor_id, date, money(amount), method, fund_id, ministry_id, None, note, user["id"]))

    entry_id = journal.create_draft(org_id, date, f"DON-{donation_id[-6:]}", "Don / dîme", "donation", [
        {"account_id": bank_acc, "fund_id": fund_id, "ministry_id": ministry_id, "debit": money(amount), "credit": 0, "description": "Encaissement don"},
        {"account_id": income_acc, "fund_id": fund_id, "ministry_id": ministry_id, "debit": 0, "credit": money(amount), "description": "Revenu don"},
    ])
    journal.post_entry(org_id, entry_id)

    with tx() as conn:
        conn.execute("UPDATE Donation SET journal_entry_id=? WHERE org_id=? AND id=?", (entry_id, org_id, donation_id))

    audit.log("donation.create", "Donation", donation_id, None, {"amount":money(amount),"method":method,"journal_entry_id":entry_id})
    return donation_id

def get_receipt_next(org_id: str):
    with tx() as conn:
        org = conn.execute("SELECT receipt_prefix, receipt_next_no FROM Organization WHERE id=?", (org_id,)).fetchone()
        return org["receipt_prefix"], org["receipt_next_no"]

def increment_receipt_no(org_id: str):
    with tx() as conn:
        conn.execute("UPDATE Organization SET receipt_next_no = receipt_next_no + 1 WHERE id=?", (org_id,))
