from __future__ import annotations
from core.db import tx
from core.utils import uid, now_iso, money
from services import journal, audit
import streamlit as st

def list_bills(org_id: str, limit:int=200):
    with tx() as conn:
        rows = conn.execute("""
            SELECT b.*, v.name AS vendor_name
            FROM Bill b
            JOIN Vendor v ON v.id=b.vendor_id
            WHERE b.org_id=?
            ORDER BY b.bill_date DESC
            LIMIT ?
        """,(org_id,limit)).fetchall()
        return [dict(r) for r in rows]

def create_bill(org_id: str, vendor_id: str, bill_no: str, bill_date: str, due_date: str|None,
                total: float, fund_id: str|None, ministry_id: str|None, attachment_path: str|None):
    user = st.session_state["user"]
    bill_id = uid("bill_")
    with tx() as conn:
        conn.execute("""INSERT INTO Bill(id,org_id,vendor_id,bill_no,bill_date,due_date,total,status,fund_id,ministry_id,attachment_path,created_by)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (bill_id, org_id, vendor_id, bill_no, bill_date, due_date, money(total), "draft", fund_id, ministry_id, attachment_path, user["id"]))
    audit.log("bill.create","Bill",bill_id,None,{"bill_no":bill_no,"total":money(total)})
    return bill_id

def submit_bill(org_id: str, bill_id: str):
    with tx() as conn:
        before = conn.execute("SELECT status FROM Bill WHERE org_id=? AND id=?", (org_id, bill_id)).fetchone()
        if not before: raise ValueError("Facture introuvable.")
        if before["status"] != "draft": raise ValueError("Seules les factures draft peuvent être soumises.")
        conn.execute("UPDATE Bill SET status='submitted' WHERE org_id=? AND id=?", (org_id, bill_id))
    audit.log("bill.submit","Bill",bill_id,{"status":before["status"]},{"status":"submitted"})

def approve_bill(org_id: str, bill_id: str, expense_account_id: str|None):
    user = st.session_state["user"]
    with tx() as conn:
        b = conn.execute("SELECT * FROM Bill WHERE org_id=? AND id=?", (org_id, bill_id)).fetchone()
        if not b: raise ValueError("Facture introuvable.")
        if b["status"] not in ("submitted","draft"): raise ValueError("Statut invalide pour approbation.")
        s = conn.execute("SELECT * FROM Settings WHERE org_id=?", (org_id,)).fetchone()
        if not s: raise ValueError("Settings manquants.")
        exp_acc = expense_account_id or s["default_bill_expense_account_id"]
        ap_acc = s["ap_account_id"]
        if not exp_acc or not ap_acc: raise ValueError("Mapping facture incomplet (dépense/A-P).")

    entry_id = journal.create_draft(org_id, b["bill_date"], f"INV-{b['bill_no']}", f"Facture {b['bill_no']}", "invoice", [
        {"account_id": exp_acc, "fund_id": b["fund_id"], "ministry_id": b["ministry_id"], "debit": money(b["total"]), "credit": 0, "description": "Charge facture"},
        {"account_id": ap_acc,  "fund_id": b["fund_id"], "ministry_id": b["ministry_id"], "debit": 0, "credit": money(b["total"]), "description": "A/P"},
    ])
    journal.post_entry(org_id, entry_id)

    with tx() as conn:
        conn.execute("""UPDATE Bill SET status='approved', journal_entry_id=? WHERE org_id=? AND id=?""", (entry_id, org_id, bill_id))
        conn.execute("""INSERT INTO Approval(id,org_id,entity_type,entity_id,requested_by,approved_by,status,comment,created_at)
                        VALUES(?,?,?,?,?,?, 'approved', ?, ?)""",
                     (uid("appr_"), org_id, "Bill", bill_id, b["created_by"], user["id"], "Approuvé", now_iso()))
    audit.log("bill.approve","Bill",bill_id,{"status":b["status"]},{"status":"approved","journal_entry_id":entry_id})

def pay_bill(org_id: str, bill_id: str, bank_account_id: str, date: str, amount: float, method: str, reference: str|None):
    user = st.session_state["user"]
    with tx() as conn:
        b = conn.execute("SELECT * FROM Bill WHERE org_id=? AND id=?", (org_id, bill_id)).fetchone()
        if not b: raise ValueError("Facture introuvable.")
        if b["status"] != "approved": raise ValueError("La facture doit être approuvée avant paiement.")
        s = conn.execute("SELECT * FROM Settings WHERE org_id=?", (org_id,)).fetchone()
        ap_acc = s["ap_account_id"]
        ba = conn.execute("SELECT * FROM BankAccount WHERE org_id=? AND id=?", (org_id, bank_account_id)).fetchone()
        if not ba: raise ValueError("Compte bancaire introuvable.")
        bank_gl = ba["gl_account_id"]

    amt = money(amount)
    entry_id = journal.create_draft(org_id, date, f"PAY-{b['bill_no']}", f"Paiement facture {b['bill_no']}", "payment", [
        {"account_id": ap_acc,  "fund_id": b["fund_id"], "ministry_id": b["ministry_id"], "debit": amt, "credit": 0, "description": "Solde A/P"},
        {"account_id": bank_gl, "fund_id": b["fund_id"], "ministry_id": b["ministry_id"], "debit": 0, "credit": amt, "description": "Paiement banque"},
    ])
    journal.post_entry(org_id, entry_id)

    pay_id = uid("pay_")
    with tx() as conn:
        conn.execute("""INSERT INTO Payment(id,org_id,vendor_id,bill_id,date,amount,method,bank_account_id,reference,created_by,journal_entry_id)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                     (pay_id, org_id, b["vendor_id"], bill_id, date, amt, method, bank_account_id, reference, user["id"], entry_id))
        conn.execute("UPDATE Bill SET status='paid' WHERE org_id=? AND id=?", (org_id, bill_id))
    audit.log("bill.pay","Bill",bill_id,{"status":"approved"},{"status":"paid","payment_id":pay_id,"journal_entry_id":entry_id})
    return pay_id
