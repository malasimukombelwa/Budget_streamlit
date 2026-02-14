from __future__ import annotations
from core.utils import uid, now_iso

def seed_demo_data(conn, org_id: str, seed_user_id: str = 'usr_seed'):
    fund_un = uid("fund_")
    fund_res = uid("fund_")
    conn.execute("INSERT INTO Fund(id,org_id,name,type,notes,is_active) VALUES(?,?,?,?,?,1)", (fund_un, org_id, "Fonds général", "unrestricted", "Non restreint"))
    conn.execute("INSERT INTO Fund(id,org_id,name,type,notes,is_active) VALUES(?,?,?,?,?,1)", (fund_res, org_id, "Fonds projet (restreint)", "restricted", "Restreint"))

    min1, min2, min3 = uid("min_"), uid("min_"), uid("min_")
    conn.execute("INSERT INTO Ministry(id,org_id,name,active) VALUES(?,?,?,1)", (min1, org_id, "Jeunesse"))
    conn.execute("INSERT INTO Ministry(id,org_id,name,active) VALUES(?,?,?,1)", (min2, org_id, "Aide sociale"))
    conn.execute("INSERT INTO Ministry(id,org_id,name,active) VALUES(?,?,?,1)", (min3, org_id, "Projet construction"))

    a_bank = uid("acc_")
    a_cash = uid("acc_")
    a_ap = uid("acc_")
    a_eq = uid("acc_")
    a_inc_tithe = uid("acc_")
    a_inc_off = uid("acc_")
    a_exp_ops = uid("acc_")
    a_exp_social = uid("acc_")
    a_exp_proj = uid("acc_")
    a_misc = uid("acc_")

    accounts = [
        (a_bank, "1000", "Banque", "Asset"),
        (a_cash, "1010", "Caisse", "Asset"),
        (a_ap, "2000", "Comptes fournisseurs (A/P)", "Liability"),
        (a_eq, "3000", "Actif net / Équité", "Equity"),
        (a_inc_tithe, "4000", "Revenus - Dîmes", "Income"),
        (a_inc_off, "4010", "Revenus - Offrandes", "Income"),
        (a_exp_ops, "5000", "Dépenses - Fonctionnement", "Expense"),
        (a_exp_social, "5010", "Dépenses - Social", "Expense"),
        (a_exp_proj, "5020", "Dépenses - Projets", "Expense"),
        (a_misc, "5090", "Dépenses - Divers", "Expense"),
    ]
    for acc_id, code, name, typ in accounts:
        conn.execute("INSERT INTO Account(id,org_id,code,name,type,is_active) VALUES(?,?,?,?,?,1)",
                     (acc_id, org_id, code, name, typ))

    bank1 = uid("ba_")
    conn.execute("INSERT INTO BankAccount(id,org_id,name,institution,account_last4,opening_balance,gl_account_id,is_active) VALUES(?,?,?,?,?,?,?,1)",
                 (bank1, org_id, "Compte principal", "Banque Démo", "1234", 2500.00, a_bank))

    conn.execute("""INSERT INTO Settings(org_id,cash_account_id,cheque_account_id,transfer_account_id,card_account_id,
                                         default_donation_income_account_id,default_bill_expense_account_id,ap_account_id)
                    VALUES(?,?,?,?,?,?,?,?)""",
                 (org_id, a_cash, a_bank, a_bank, a_bank, a_inc_tithe, a_exp_ops, a_ap))

    # Opening entry: bank 2500 / equity 2500
    je_open = uid("je_")
    conn.execute("""INSERT INTO JournalEntry(id,org_id,entry_date,ref,memo,source,status,created_by,posted_by,posted_at)
                    VALUES(?,?,?,?,?,'manual','posted',?,?,?)""",
                 (je_open, org_id, "2026-01-01", "OPEN", "Solde d'ouverture", seed_user_id, seed_user_id, now_iso()))
    conn.execute("INSERT INTO JournalLine(id,entry_id,account_id,debit,credit,description) VALUES(?,?,?,?,?,?)",
                 (uid("jl_"), je_open, a_bank, 2500.00, 0.0, "Ouverture banque"))
    conn.execute("INSERT INTO JournalLine(id,entry_id,account_id,debit,credit,description) VALUES(?,?,?,?,?,?)",
                 (uid("jl_"), je_open, a_eq, 0.0, 2500.00, "Ouverture équité"))

    for i, (date, amt, acc) in enumerate([("2026-01-10", 120.50, a_exp_ops), ("2026-01-15", 75.00, a_exp_social)]):
        je = uid("je_")
        conn.execute("""INSERT INTO JournalEntry(id,org_id,entry_date,ref,memo,source,status,created_by,posted_by,posted_at)
                        VALUES(?,?,?,?,?,'manual','posted',?,?,?)""",
                     (je, org_id, date, f"EXP-{i+1}", "Dépense démo", seed_user_id, seed_user_id, now_iso()))
        conn.execute("INSERT INTO JournalLine(id,entry_id,account_id,debit,credit,description) VALUES(?,?,?,?,?,?)",
                     (uid("jl_"), je, acc, amt, 0.0, "Charge"))
        conn.execute("INSERT INTO JournalLine(id,entry_id,account_id,debit,credit,description) VALUES(?,?,?,?,?,?)",
                     (uid("jl_"), je, a_bank, 0.0, amt, "Paiement banque"))

    for date, desc, amt in [("2026-01-02","Dépôt initial", 2500.00), ("2026-01-10","Paiement fonctionnement", -120.50), ("2026-01-15","Aide sociale", -75.00)]:
        conn.execute("""INSERT INTO BankStatementLine(id,org_id,bank_account_id,date,description,amount,fit_id,imported_at,reconciled)
                        VALUES(?,?,?,?,?,?,?,?,0)""",
                     (uid("bsl_"), org_id, bank1, date, desc, amt, None, now_iso()))
