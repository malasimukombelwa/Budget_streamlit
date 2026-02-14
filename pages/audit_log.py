from __future__ import annotations
import streamlit as st
import pandas as pd
from core.auth import require_perm, current_org
from core.db import tx
from services.io_utils import df_to_excel_bytes

def render():
    org = current_org()
    require_perm("audit.view")
    st.title("🧾 Audit log")
    with tx() as conn:
        rows = conn.execute("""
          SELECT al.created_at, u.name AS user_name, al.action, al.entity_type, al.entity_id
          FROM AuditLog al
          JOIN User u ON u.id=al.user_id
          WHERE al.org_id=?
          ORDER BY al.created_at DESC
          LIMIT 500
        """,(org["id"],)).fetchall()
    df = pd.DataFrame([dict(r) for r in rows])
    if df.empty:
        st.info("Aucun événement.")
        return
    st.dataframe(df, use_container_width=True, hide_index=True)
    require_perm("audit.export")
    st.download_button("Export Excel", df_to_excel_bytes(df), "audit_log.xlsx")
