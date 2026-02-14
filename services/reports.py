from __future__ import annotations
import pandas as pd
from core.db import tx
from core.utils import money

def _date_clause(field: str, start: str|None, end: str|None):
    clauses=[]; params=[]
    if start:
        clauses.append(f"{field} >= ?"); params.append(start)
    if end:
        clauses.append(f"{field} <= ?"); params.append(end)
    return (" AND ".join(clauses), params)

def trial_balance(org_id: str, start: str|None, end: str|None, fund_id: str|None, ministry_id: str|None):
    where = ["je.org_id=?","je.status='posted'"]
    params=[org_id]
    dc, dp = _date_clause("je.entry_date", start, end)
    if dc: where.append(dc); params += dp
    if fund_id: where.append("jl.fund_id=?"); params.append(fund_id)
    if ministry_id: where.append("jl.ministry_id=?"); params.append(ministry_id)

    sql = f"""
      SELECT a.code, a.name, a.type,
             SUM(jl.debit) AS debit, SUM(jl.credit) AS credit
      FROM JournalLine jl
      JOIN JournalEntry je ON je.id = jl.entry_id
      JOIN Account a ON a.id = jl.account_id
      WHERE {' AND '.join(where)}
      GROUP BY a.code, a.name, a.type
      ORDER BY a.code
    """
    with tx() as conn:
        rows = conn.execute(sql, params).fetchall()
    df = pd.DataFrame([dict(r) for r in rows])
    if df.empty:
        return df
    df["debit"]=df["debit"].fillna(0).map(money)
    df["credit"]=df["credit"].fillna(0).map(money)
    df["solde"]= (df["debit"]-df["credit"]).map(money)
    return df

def general_ledger(org_id: str, account_id: str, start: str|None, end: str|None, fund_id: str|None, ministry_id: str|None):
    where = ["je.org_id=?","je.status='posted'","jl.account_id=?"]
    params=[org_id, account_id]
    dc, dp = _date_clause("je.entry_date", start, end)
    if dc: where.append(dc); params += dp
    if fund_id: where.append("jl.fund_id=?"); params.append(fund_id)
    if ministry_id: where.append("jl.ministry_id=?"); params.append(ministry_id)

    sql = f"""
      SELECT je.entry_date, je.ref, je.memo, jl.description, jl.debit, jl.credit
      FROM JournalLine jl
      JOIN JournalEntry je ON je.id = jl.entry_id
      WHERE {' AND '.join(where)}
      ORDER BY je.entry_date, je.id
    """
    with tx() as conn:
        rows = conn.execute(sql, params).fetchall()
    df = pd.DataFrame([dict(r) for r in rows])
    if df.empty: return df
    df["debit"]=df["debit"].fillna(0).map(money)
    df["credit"]=df["credit"].fillna(0).map(money)
    df["solde_cumul"]= (df["debit"]-df["credit"]).cumsum().map(money)
    return df

def income_statement(org_id: str, start: str|None, end: str|None, fund_id: str|None, ministry_id: str|None):
    tb = trial_balance(org_id, start, end, fund_id, ministry_id)
    if tb.empty: return tb
    is_df = tb[tb["type"].isin(["Income","Expense"])].copy()
    is_df["montant"] = is_df.apply(lambda r: money((r["credit"]-r["debit"]) if r["type"]=="Income" else (r["debit"]-r["credit"])), axis=1)
    return is_df[["code","name","type","montant"]].sort_values(["type","code"])

def balance_sheet(org_id: str, as_of: str, fund_id: str|None, ministry_id: str|None):
    tb = trial_balance(org_id, None, as_of, fund_id, ministry_id)
    if tb.empty: return tb
    bs = tb[tb["type"].isin(["Asset","Liability","Equity"])].copy()
    bs["montant"] = bs.apply(lambda r: money((r["debit"]-r["credit"]) if r["type"]=="Asset" else (r["credit"]-r["debit"])), axis=1)
    return bs[["code","name","type","montant"]].sort_values(["type","code"])

def donations_report(org_id: str, start: str|None, end: str|None):
    where=["org_id=?"]; params=[org_id]
    dc, dp = _date_clause("date", start, end)
    if dc: where.append(dc); params += dp
    sql=f"""
      SELECT date, amount, method, campaign,
             coalesce((SELECT name FROM Donor WHERE Donor.id = Donation.donor_id), 'Anonyme') as donor_name
      FROM Donation
      WHERE {' AND '.join(where)}
      ORDER BY date DESC
    """
    with tx() as conn:
        rows=conn.execute(sql, params).fetchall()
    df=pd.DataFrame([dict(r) for r in rows])
    if df.empty: return df
    df["amount"]=df["amount"].map(money)
    return df
