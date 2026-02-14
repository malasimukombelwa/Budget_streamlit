-- SQLite schema for Église – Finance & Budget

CREATE TABLE IF NOT EXISTS Organization (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  address TEXT,
  fiscal_year_start_month INTEGER NOT NULL DEFAULT 1 CHECK (fiscal_year_start_month BETWEEN 1 AND 12),
  currency TEXT NOT NULL DEFAULT 'CAD',
  logo_url TEXT,
  receipt_prefix TEXT DEFAULT 'REC-',
  receipt_next_no INTEGER NOT NULL DEFAULT 1,
  charity_registration_no TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS User (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 1,
  last_login TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS OrganizationMember (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES User(id) ON DELETE CASCADE,
  role TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  UNIQUE(org_id, user_id)
);

CREATE TABLE IF NOT EXISTS Fund (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  type TEXT NOT NULL CHECK (type IN ('restricted','unrestricted')),
  notes TEXT,
  is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS Ministry (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS Account (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  code TEXT NOT NULL,
  name TEXT NOT NULL,
  type TEXT NOT NULL CHECK (type IN ('Asset','Liability','Equity','Income','Expense')),
  parent_id TEXT REFERENCES Account(id),
  is_active INTEGER NOT NULL DEFAULT 1,
  UNIQUE(org_id, code)
);

CREATE TABLE IF NOT EXISTS JournalEntry (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  entry_date TEXT NOT NULL,
  ref TEXT,
  memo TEXT,
  source TEXT NOT NULL CHECK (source IN ('manual','import','donation','invoice','payment','reconcile')),
  status TEXT NOT NULL CHECK (status IN ('draft','posted','reversed')) DEFAULT 'draft',
  created_by TEXT NOT NULL REFERENCES User(id),
  posted_by TEXT REFERENCES User(id),
  posted_at TEXT,
  reversed_by TEXT REFERENCES User(id),
  reversed_at TEXT
);

CREATE TABLE IF NOT EXISTS JournalLine (
  id TEXT PRIMARY KEY,
  entry_id TEXT NOT NULL REFERENCES JournalEntry(id) ON DELETE CASCADE,
  account_id TEXT NOT NULL REFERENCES Account(id),
  fund_id TEXT REFERENCES Fund(id),
  ministry_id TEXT REFERENCES Ministry(id),
  debit REAL NOT NULL DEFAULT 0 CHECK (debit >= 0),
  credit REAL NOT NULL DEFAULT 0 CHECK (credit >= 0),
  description TEXT,
  CHECK (NOT (debit > 0 AND credit > 0))
);

CREATE TABLE IF NOT EXISTS Donor (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  email TEXT,
  phone TEXT,
  address TEXT,
  is_anonymous INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS Donation (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  donor_id TEXT REFERENCES Donor(id),
  date TEXT NOT NULL,
  amount REAL NOT NULL CHECK (amount > 0),
  method TEXT NOT NULL CHECK (method IN ('cash','cheque','transfer','card')),
  fund_id TEXT REFERENCES Fund(id),
  ministry_id TEXT REFERENCES Ministry(id),
  campaign TEXT,
  note TEXT,
  created_by TEXT NOT NULL REFERENCES User(id),
  journal_entry_id TEXT REFERENCES JournalEntry(id)
);

CREATE TABLE IF NOT EXISTS Receipt (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  donation_id TEXT NOT NULL REFERENCES Donation(id) ON DELETE CASCADE,
  receipt_no TEXT NOT NULL,
  issued_date TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('issued','void')) DEFAULT 'issued',
  pdf_path TEXT,
  void_reason TEXT,
  UNIQUE(org_id, receipt_no),
  UNIQUE(donation_id)
);

CREATE TABLE IF NOT EXISTS Vendor (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  email TEXT,
  phone TEXT,
  address TEXT
);

CREATE TABLE IF NOT EXISTS Bill (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  vendor_id TEXT NOT NULL REFERENCES Vendor(id),
  bill_no TEXT NOT NULL,
  bill_date TEXT NOT NULL,
  due_date TEXT,
  total REAL NOT NULL CHECK (total > 0),
  status TEXT NOT NULL CHECK (status IN ('draft','submitted','approved','paid','void')) DEFAULT 'draft',
  fund_id TEXT REFERENCES Fund(id),
  ministry_id TEXT REFERENCES Ministry(id),
  attachment_path TEXT,
  created_by TEXT NOT NULL REFERENCES User(id),
  journal_entry_id TEXT REFERENCES JournalEntry(id)
);

CREATE TABLE IF NOT EXISTS BankAccount (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  institution TEXT,
  account_last4 TEXT,
  opening_balance REAL NOT NULL DEFAULT 0,
  gl_account_id TEXT NOT NULL REFERENCES Account(id),
  is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS Payment (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  vendor_id TEXT REFERENCES Vendor(id),
  bill_id TEXT REFERENCES Bill(id),
  date TEXT NOT NULL,
  amount REAL NOT NULL CHECK (amount > 0),
  method TEXT,
  bank_account_id TEXT NOT NULL REFERENCES BankAccount(id),
  reference TEXT,
  created_by TEXT NOT NULL REFERENCES User(id),
  journal_entry_id TEXT REFERENCES JournalEntry(id)
);

CREATE TABLE IF NOT EXISTS BankStatementLine (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  bank_account_id TEXT NOT NULL REFERENCES BankAccount(id) ON DELETE CASCADE,
  date TEXT NOT NULL,
  description TEXT NOT NULL,
  amount REAL NOT NULL,
  fit_id TEXT,
  imported_at TEXT NOT NULL,
  matched_journal_entry_id TEXT REFERENCES JournalEntry(id),
  reconciled INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS Reconciliation (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  bank_account_id TEXT NOT NULL REFERENCES BankAccount(id) ON DELETE CASCADE,
  period_start TEXT NOT NULL,
  period_end TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('draft','completed')) DEFAULT 'draft',
  created_by TEXT NOT NULL REFERENCES User(id),
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ReconciliationItem (
  id TEXT PRIMARY KEY,
  reconciliation_id TEXT NOT NULL REFERENCES Reconciliation(id) ON DELETE CASCADE,
  statement_line_id TEXT NOT NULL REFERENCES BankStatementLine(id),
  journal_entry_id TEXT REFERENCES JournalEntry(id),
  status TEXT NOT NULL CHECK (status IN ('matched','manual','unmatched')) DEFAULT 'unmatched'
);

CREATE TABLE IF NOT EXISTS Budget (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  year INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('draft','approved','locked')) DEFAULT 'draft',
  created_by TEXT NOT NULL REFERENCES User(id),
  approved_by TEXT REFERENCES User(id),
  approved_at TEXT
);

CREATE TABLE IF NOT EXISTS BudgetLine (
  id TEXT PRIMARY KEY,
  budget_id TEXT NOT NULL REFERENCES Budget(id) ON DELETE CASCADE,
  account_id TEXT NOT NULL REFERENCES Account(id),
  fund_id TEXT REFERENCES Fund(id),
  ministry_id TEXT REFERENCES Ministry(id),
  month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
  planned_amount REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS Attachment (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  file_path TEXT NOT NULL,
  file_name TEXT NOT NULL,
  uploaded_by TEXT NOT NULL REFERENCES User(id),
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS AuditLog (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES User(id),
  action TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT,
  before_json TEXT,
  after_json TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Approval (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES Organization(id) ON DELETE CASCADE,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  requested_by TEXT NOT NULL REFERENCES User(id),
  approved_by TEXT REFERENCES User(id),
  status TEXT NOT NULL CHECK (status IN ('pending','approved','rejected')) DEFAULT 'pending',
  comment TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Settings (
  org_id TEXT PRIMARY KEY REFERENCES Organization(id) ON DELETE CASCADE,
  cash_account_id TEXT,
  cheque_account_id TEXT,
  transfer_account_id TEXT,
  card_account_id TEXT,
  default_donation_income_account_id TEXT,
  default_bill_expense_account_id TEXT,
  ap_account_id TEXT
);
