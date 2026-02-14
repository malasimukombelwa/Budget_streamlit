from __future__ import annotations
import pandas as pd
from core.db import tx
from core.utils import uid, now_iso, money
from services import audit

def list_bank_accounts(org_id: str):
    with tx() as conn:
        rows = conn.execute("""
          SELECT ba.*, a.code AS gl_code, a.name AS gl_name
          FROM BankAccount ba JOIN Account a ON a.id=ba.gl_account_id
          WHERE ba.org_id=? AND ba.is_active=1
          ORDER BY ba.name
        """,(org_id,)).fetchall()
        return [dict(r) for r in rows]

def import_statement_csv(org_id: str, bank_account_id: str, df: pd.DataFrame):
    required = {"date","description","amount"}
    if not required.issubset(set(map(str.lower, df.columns))):
        raise ValueError("CSV invalide. Colonnes requises: date, description, amount")
    cols = {c.lower(): c for c in df.columns}
    df2 = df[[cols["date"], cols["description"], cols["amount"]]].copy()
    df2.columns = ["date","description","amount"]
    df2["amount"] = df2["amount"].astype(float)
    with tx() as conn:
        for _, r in df2.iterrows():
            conn.execute("""INSERT INTO BankStatementLine(id,org_id,bank_account_id,date,description,amount,fit_id,imported_at,reconciled)
                            VALUES(?,?,?,?,?,?,?,?,0)""",
                         (uid("bsl_"), org_id, bank_account_id, str(r["date"])[:10], str(r["description"]), money(r["amount"]), None, now_iso()))
    audit.log("bank.import","BankStatementLine",None,None,{"rows":len(df2)})

def list_statement_lines(org_id: str, bank_account_id: str, start: str|None, end: str|None, only_unreconciled: bool=True):
    where=["org_id=?","bank_account_id=?"]; params=[org_id,bank_account_id]
    if start: where.append("date>=?"); params.append(start)
    if end: where.append("date<=?"); params.append(end)
    if only_unreconciled: where.append("reconciled=0")
    sql=f"SELECT * FROM BankStatementLine WHERE {' AND '.join(where)} ORDER BY date DESC"
    with tx() as conn:
        rows=conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

def mark_reconciled(org_id: str, statement_line_id: str, reconciled: bool=True):
    with tx() as conn:
        before = conn.execute("SELECT reconciled FROM BankStatementLine WHERE org_id=? AND id=?", (org_id, statement_line_id)).fetchone()
        if not before: raise ValueError("Ligne relevé introuvable.")
        conn.execute("UPDATE BankStatementLine SET reconciled=? WHERE org_id=? AND id=?", (1 if reconciled else 0, org_id, statement_line_id))
    audit.log("reconciliation.reconciled","BankStatementLine",statement_line_id,{"reconciled":before["reconciled"]},{"reconciled":1 if reconciled else 0})
