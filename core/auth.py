from __future__ import annotations
import bcrypt
import streamlit as st
from core.db import tx
from core.utils import now_iso, uid

ROLE_PERMS = {
  "Administrateur": {"*"},
  "Trésorier": {
    "dashboard.view",
    "journal.read","journal.write","journal.post","journal.reverse",
    "donations.read","donations.write","donations.import",
    "receipts.generate","receipts.void",
    "vendors.read","vendors.write",
    "bills.read","bills.write","bills.approve","bills.pay",
    "bank.read","bank.import","reconciliation.run",
    "budget.read","budget.write","budget.approve","budget.lock",
    "reports.view","reports.export",
    "audit.view","audit.export",
    "admin.manage",
  },
  "Pasteur/Direction": {"dashboard.view","reports.view"},
  "Secrétariat": {"dashboard.view","donations.read","donations.write","donations.import","receipts.generate","receipts.void"},
  "Auditeur": {"dashboard.view","reports.view","reports.export","audit.view","audit.export","journal.read","donations.read","bills.read","bank.read","budget.read"},
}

def hash_pw(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def check_pw(password: str, pw_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), pw_hash.encode("utf-8"))
    except Exception:
        return False

def current_user():
    return st.session_state.get("user")

def current_org():
    return st.session_state.get("org")

def require_login():
    if not current_user():
        st.warning("Veuillez vous connecter.")
        st.stop()

def user_permissions(role: str) -> set[str]:
    return ROLE_PERMS.get(role, set())

def has_perm(perm: str) -> bool:
    u = current_user()
    if not u:
        return False
    perms = user_permissions(u.get("role"))
    return "*" in perms or perm in perms

def require_perm(perm: str):
    if not has_perm(perm):
        st.error("Accès refusé : permission insuffisante.")
        st.stop()

def login(email: str, password: str):
    with tx() as conn:
        user = conn.execute("SELECT * FROM User WHERE email=? AND is_active=1", (email.lower().strip(),)).fetchone()
        if not user:
            return False, "Utilisateur introuvable ou désactivé."
        if not check_pw(password, user["password_hash"]):
            return False, "Mot de passe incorrect."
        member = conn.execute("""
          SELECT om.*, o.name AS org_name
          FROM OrganizationMember om
          JOIN Organization o ON o.id = om.org_id
          WHERE om.user_id=? AND om.is_active=1
          LIMIT 1
        """, (user["id"],)).fetchone()
        if not member:
            return False, "Aucune organisation liée à ce compte."
        conn.execute("UPDATE User SET last_login=? WHERE id=?", (now_iso(), user["id"]))
        st.session_state["user"] = {"id": user["id"], "name": user["name"], "email": user["email"], "role": member["role"], "org_id": member["org_id"]}
        st.session_state["org"] = {"id": member["org_id"], "name": member["org_name"]}
        return True, "OK"

def logout():
    for k in ["user","org"]:
        if k in st.session_state:
            del st.session_state[k]

def seed_users_and_org(conn):
    existing = conn.execute("SELECT COUNT(*) c FROM User").fetchone()["c"]
    if existing > 0:
        return

    org_id = uid("org_")
    conn.execute(
        """INSERT INTO Organization(id,name,address,fiscal_year_start_month,currency,receipt_prefix,receipt_next_no,created_at)
           VALUES(?,?,?,?,?,?,?,?)""",
        (org_id, "Église Démo Québec", "Québec, Canada", 1, "CAD", "REC-", 1, now_iso()),
    )

    # IMPORTANT: les écritures seed (JournalEntry) référencent created_by/posted_by (FK -> User.id).
    # On crée donc un utilisateur système seed avant d'insérer des écritures comptables.
    seed_user_id = "usr_seed"
    conn.execute(
        "INSERT INTO User(id,name,email,password_hash,is_active,created_at) VALUES(?,?,?,?,?,?)",
        (seed_user_id, "Système (Seed)", "seed@demo.ca", hash_pw("Admin123!"), 0, now_iso()),
    )

    # Données de démo (comptes, fonds, ministères, écritures, relevé bancaire)
    from services.seed import seed_demo_data
    seed_demo_data(conn, org_id, seed_user_id)

    users = [
        ("Admin", "admin@demo.ca", "Administrateur"),
        ("Trésorier", "tresorier@demo.ca", "Trésorier"),
        ("Direction", "direction@demo.ca", "Pasteur/Direction"),
        ("Secrétariat", "secretariat@demo.ca", "Secrétariat"),
        ("Auditeur", "auditeur@demo.ca", "Auditeur"),
    ]
    pw = "Admin123!"
    for name, email, role in users:
        user_id = uid("usr_")
        conn.execute(
            "INSERT INTO User(id,name,email,password_hash,is_active,created_at) VALUES(?,?,?,?,?,?)",
            (user_id, name, email, hash_pw(pw), 1, now_iso()),
        )
        conn.execute(
            "INSERT INTO OrganizationMember(id,org_id,user_id,role,is_active,created_at) VALUES(?,?,?,?,?,?)",
            (uid("m_"), org_id, user_id, role, 1, now_iso()),
        )
