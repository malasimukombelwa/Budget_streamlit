from __future__ import annotations
from core.db import tx
from core.utils import uid, now_iso, to_json
import streamlit as st

def log(action: str, entity_type: str, entity_id: str | None, before: dict | None, after: dict | None):
    user = st.session_state.get("user")
    org = st.session_state.get("org")
    if not user or not org:
        return
    with tx() as conn:
        conn.execute("""INSERT INTO AuditLog(id,org_id,user_id,action,entity_type,entity_id,before_json,after_json,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?)""",
                     (uid("aud_"), org["id"], user["id"], action, entity_type, entity_id, to_json(before), to_json(after), now_iso()))
