# Église – Finance & Budget (Streamlit + SQLite) 🇨🇦 (FR)

Application web locale **Streamlit** avec base **SQLite** pour la gestion **comptabilité + budget + dons** d'une Église au Québec.

## Fonctionnalités (MVP complet)
- Auth (email + mot de passe), session
- Multi‑utilisateurs + RBAC (Admin, Trésorier, Direction, Secrétariat, Auditeur)
- Multi‑organisation (org_id partout) — la démo crée 1 org
- Comptabilité en partie double (JournalEntry/JournalLine)
- Dons → écriture automatique (banque/caisse + revenu) + reçus PDF
- Factures (Bills) + workflow approbation + paiement → écritures auto
- Budget annuel mensuel (draft/approved/locked) + Budget vs Réel
- Banque: comptes, import relevé CSV, rapprochement, état PDF
- Rapports: Grand livre, Balance de vérification, Résultats, Bilan, Fonds/Ministères (via filtres), Budget vs Réel, Dons, Reçus, Aging (MVP)
- Export Excel (toutes listes + rapports) + Export PDF (rapports + reçus)
- Import Excel: templates téléchargeables (MVP prêt à étendre)
- AuditLog immuable (insert‑only) pour actions clés

## Installation
1) Crée un environnement virtuel
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
```

2) Installe les dépendances
```bash
pip install -r requirements.txt
```

3) Lance l'app
```bash
streamlit run app.py
```

## Connexion démo
Seed automatique au 1er lancement:

- Admin: `admin@demo.ca` / `Admin123!`
- Trésorier: `tresorier@demo.ca` / `Admin123!`
- Direction: `direction@demo.ca` / `Admin123!`
- Secrétariat: `secretariat@demo.ca` / `Admin123!`
- Auditeur: `auditeur@demo.ca` / `Admin123!`

## Données & fichiers
- Base SQLite: `data/app.db`
- PDFs/Excel/attachments: `data/files/`
