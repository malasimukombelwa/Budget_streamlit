from __future__ import annotations
import pandas as pd
from core.db import tx
from core.utils import uid, now_iso, money
from services import audit
import streamlit as st

def list_budgets(org_id: str):
    with tx() as conn:
        rows = conn.execute("SELECT * FROM Budget WHERE org_id=? ORDER BY year DESC", (org_id,)).fetchall()
        return [dict(r) for r in rows]

def create_budget(org_id: str, year: int):
    user = st.session_state["user"]
    bid = uid("bud_")
    with tx() as conn:
        conn.execute("INSERT INTO Budget(id,org_id,year,status,created_by) VALUES(?,?,?,?,?)", (bid, org_id, year, "draft", user["id"]))
    audit.log("budget.create","Budget",bid,None,{"year":year})
    return bid

def set_status(org_id: str, budget_id: str, status: str):
    user = st.session_state["user"]
    with tx() as conn:
        b = conn.execute("SELECT * FROM Budget WHERE org_id=? AND id=?", (org_id, budget_id)).fetchone()
        if not b: raise ValueError("Budget introuvable.")
        if b["status"] == "locked":
            raise ValueError("Budget déjà verrouillé.")
        if status == "approved":
            conn.execute("UPDATE Budget SET status='approved', approved_by=?, approved_at=? WHERE org_id=? AND id=?",
                         (user["id"], now_iso(), org_id, budget_id))
        elif status == "locked":
            conn.execute("UPDATE Budget SET status='locked' WHERE org_id=? AND id=?", (org_id, budget_id))
        else:
            conn.execute("UPDATE Budget SET status=? WHERE org_id=? AND id=?", (status, org_id, budget_id))
    audit.log("budget.status","Budget",budget_id,{"status":b["status"]},{"status":status})

def upsert_line(org_id: str, budget_id: str, account_id: str, fund_id: str|None, ministry_id: str|None, month: int, planned_amount: float):
    with tx() as conn:
        b = conn.execute("SELECT status FROM Budget WHERE org_id=? AND id=?", (org_id, budget_id)).fetchone()
        if not b: raise ValueError("Budget introuvable.")
        if b["status"] == "locked":
            raise ValueError("Budget verrouillé: modification interdite.")
        existing = conn.execute("""SELECT * FROM BudgetLine
                                  WHERE budget_id=? AND account_id=? AND ifnull(fund_id,'')=ifnull(?, '') AND ifnull(ministry_id,'')=ifnull(?, '') AND month=?""",
                                (budget_id, account_id, fund_id, ministry_id, month)).fetchone()
        if existing:
            conn.execute("UPDATE BudgetLine SET planned_amount=? WHERE id=?", (money(planned_amount), existing["id"]))
            line_id = existing["id"]
        else:
            line_id = uid("bl_")
            conn.execute("""INSERT INTO BudgetLine(id,budget_id,account_id,fund_id,ministry_id,month,planned_amount)
                            VALUES(?,?,?,?,?,?,?)""", (line_id, budget_id, account_id, fund_id, ministry_id, month, money(planned_amount)))
    audit.log("budgetline.upsert","BudgetLine",line_id,None,{"planned_amount":money(planned_amount)})
    return line_id

def budget_vs_actual(org_id: str, budget_id: str, start: str, end: str):
    with tx() as conn:
        rows = conn.execute("""
          SELECT a.code, a.name, a.type, bl.month, SUM(bl.planned_amount) planned
          FROM BudgetLine bl
          JOIN Account a ON a.id = bl.account_id
          WHERE bl.budget_id=?
          GROUP BY a.code,a.name,a.type,bl.month
          ORDER BY a.code, bl.month
        """, (budget_id,)).fetchall()
    dfp = pd.DataFrame([dict(r) for r in rows])
    if dfp.empty:
        return dfp
    with tx() as conn:
        act = conn.execute("""
          SELECT a.code, a.name, a.type,
                 CAST(substr(je.entry_date,6,2) AS INTEGER) AS month,
                 SUM(CASE WHEN a.type='Income' THEN (jl.credit - jl.debit) ELSE (jl.debit - jl.credit) END) AS actual
          FROM JournalLine jl
          JOIN JournalEntry je ON je.id=jl.entry_id
          JOIN Account a ON a.id=jl.account_id
          WHERE je.org_id=? AND je.status='posted' AND je.entry_date BETWEEN ? AND ? AND a.type IN ('Income','Expense')
          GROUP BY a.code,a.name,a.type,month
          ORDER BY a.code,month
        """, (org_id, start, end)).fetchall()
    dfa = pd.DataFrame([dict(r) for r in act])
    out = dfp.merge(dfa, on=["code","name","type","month"], how="left")
    out["actual"] = out["actual"].fillna(0).map(money)
    out["planned"] = out["planned"].fillna(0).map(money)
    out["variance"] = (out["actual"] - out["planned"]).map(money)
    return out
