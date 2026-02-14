from __future__ import annotations
from core.db import tx
from core.utils import uid, now_iso, money
from services import audit
import streamlit as st

def list_entries(org_id: str, limit: int = 200):
    with tx() as conn:
        rows = conn.execute("""
            SELECT je.*, u.name AS created_by_name
            FROM JournalEntry je
            LEFT JOIN User u ON u.id = je.created_by
            WHERE je.org_id=?
            ORDER BY je.entry_date DESC
            LIMIT ?
        """, (org_id, limit)).fetchall()
        return [dict(r) for r in rows]

def get_entry(org_id: str, entry_id: str):
    with tx() as conn:
        je = conn.execute("SELECT * FROM JournalEntry WHERE org_id=? AND id=?", (org_id, entry_id)).fetchone()
        if not je: return None, []
        lines = conn.execute("""
            SELECT jl.*, a.code as account_code, a.name as account_name
            FROM JournalLine jl
            JOIN Account a ON a.id = jl.account_id
            WHERE jl.entry_id=?
            ORDER BY a.code
        """, (entry_id,)).fetchall()
        return dict(je), [dict(x) for x in lines]

def create_draft(org_id: str, entry_date: str, ref: str, memo: str, source: str, lines: list[dict]):
    user = st.session_state["user"]
    entry_id = uid("je_")
    with tx() as conn:
        conn.execute("""INSERT INTO JournalEntry(id,org_id,entry_date,ref,memo,source,status,created_by)
                        VALUES(?,?,?,?,?,?, 'draft', ?)""",
                     (entry_id, org_id, entry_date, ref, memo, source, user["id"]))
        for ln in lines:
            conn.execute("""INSERT INTO JournalLine(id,entry_id,account_id,fund_id,ministry_id,debit,credit,description)
                            VALUES(?,?,?,?,?,?,?,?)""",
                         (uid("jl_"), entry_id, ln["account_id"], ln.get("fund_id"), ln.get("ministry_id"),
                          money(ln.get("debit",0)), money(ln.get("credit",0)), ln.get("description")))
    audit.log("journal.create", "JournalEntry", entry_id, None, {"entry_date":entry_date,"ref":ref,"memo":memo,"source":source})
    return entry_id

def validate_balanced(entry_id: str) -> tuple[bool, str]:
    with tx() as conn:
        s = conn.execute("SELECT SUM(debit) d, SUM(credit) c FROM JournalLine WHERE entry_id=?", (entry_id,)).fetchone()
        d = money(s["d"] or 0); c = money(s["c"] or 0)
        if d <= 0 or c <= 0:
            return False, "Débit/Crédit total doit être > 0."
        if d != c:
            return False, f"Écriture non équilibrée: débit={d:.2f} crédit={c:.2f}"
        return True, "OK"

def post_entry(org_id: str, entry_id: str):
    ok, msg = validate_balanced(entry_id)
    if not ok:
        raise ValueError(msg)
    user = st.session_state["user"]
    with tx() as conn:
        before = conn.execute("SELECT status FROM JournalEntry WHERE org_id=? AND id=?", (org_id, entry_id)).fetchone()
        if not before: raise ValueError("Écriture introuvable.")
        if before["status"] != "draft": raise ValueError("Seules les écritures en brouillon peuvent être postées.")
        conn.execute("""UPDATE JournalEntry SET status='posted', posted_by=?, posted_at=?
                        WHERE org_id=? AND id=?""",
                     (user["id"], now_iso(), org_id, entry_id))
    audit.log("journal.post", "JournalEntry", entry_id, {"status": before["status"]}, {"status":"posted"})
    return True

def reverse_entry(org_id: str, entry_id: str):
    user = st.session_state["user"]
    je, lines = get_entry(org_id, entry_id)
    if not je: raise ValueError("Écriture introuvable.")
    if je["status"] != "posted":
        raise ValueError("Seules les écritures postées peuvent être renversées.")
    rev_id = uid("je_")
    with tx() as conn:
        conn.execute("""INSERT INTO JournalEntry(id,org_id,entry_date,ref,memo,source,status,created_by,posted_by,posted_at)
                        VALUES(?,?,?,?,?,'manual','posted',?,?,?)""",
                     (rev_id, org_id, je["entry_date"], f"REV-{je['ref'] or je['id'][-6:]}", f"Renversement: {je.get('memo') or ''}".strip(),
                      user["id"], user["id"], now_iso()))
        for ln in lines:
            conn.execute("""INSERT INTO JournalLine(id,entry_id,account_id,fund_id,ministry_id,debit,credit,description)
                            VALUES(?,?,?,?,?,?,?,?)""",
                         (uid("jl_"), rev_id, ln["account_id"], ln.get("fund_id"), ln.get("ministry_id"),
                          money(ln.get("credit",0)), money(ln.get("debit",0)), "Renversement"))
        conn.execute("""UPDATE JournalEntry SET status='reversed', reversed_by=?, reversed_at=?
                        WHERE org_id=? AND id=?""", (user["id"], now_iso(), org_id, entry_id))
    audit.log("journal.reverse", "JournalEntry", entry_id, {"status":"posted"}, {"status":"reversed","reversal_entry":rev_id})
    return rev_id
