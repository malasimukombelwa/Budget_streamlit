from __future__ import annotations
import io
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm

def df_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Données") -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
    return buf.getvalue()

def simple_pdf(title: str, subtitle: str, lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 2*cm
    c.setFont("Helvetica-Bold", 14)
    c.drawString(2*cm, y, title)
    y -= 0.8*cm
    c.setFont("Helvetica", 10)
    if subtitle:
        c.drawString(2*cm, y, subtitle)
        y -= 0.6*cm
    c.setFont("Helvetica", 9)
    for t in lines:
        if y < 2*cm:
            c.showPage()
            y = height - 2*cm
            c.setFont("Helvetica", 9)
        c.drawString(2*cm, y, t[:140])
        y -= 0.45*cm
    c.showPage()
    c.save()
    return buf.getvalue()

def template_donations() -> pd.DataFrame:
    return pd.DataFrame([
        {"date":"2026-01-20","amount":50.00,"method":"cash","donor_name":"Jean Dupont","donor_email":"jean@example.com","fund":"Fonds général","ministry":"Jeunesse","note":"Offrande"},
    ])

def template_budgetlines() -> pd.DataFrame:
    return pd.DataFrame([
        {"year":2026,"account_code":"5000","fund":"Fonds général","ministry":"Jeunesse","month":1,"planned_amount":200.00},
    ])

def template_journalentries() -> pd.DataFrame:
    return pd.DataFrame([
        {"entry_date":"2026-01-25","ref":"MAN-001","memo":"Exemple import","source":"import","line_account_code":"5000","debit":100,"credit":0,"fund":"Fonds général","ministry":"Jeunesse","description":"Charge"},
        {"entry_date":"2026-01-25","ref":"MAN-001","memo":"Exemple import","source":"import","line_account_code":"1000","debit":0,"credit":100,"fund":"Fonds général","ministry":"Jeunesse","description":"Banque"},
    ])
