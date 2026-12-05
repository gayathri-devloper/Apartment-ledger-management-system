# Apartment Maintenance & Utility Bill Ledger
MCA III Semester - Python Mini-Project (Property Management)

Built with Python Tkinter/ttk (GUI) and SQLite (database). No third-party packages are needed.

## How to run
1. Install Python 3.8 or later (Tkinter and sqlite3 come with it; on Ubuntu/Debian: `sudo apt install python3-tk`).
2. Run:
   ```
   python apartment_ledger.py
   ```
3. The database file `apartment_ledger.db` is created automatically in the same folder.

## Database schema
- **flats**(flat_id PK AUTOINCREMENT, flat_no, block, owner_name, phone, area_sqft) - UNIQUE(block, flat_no)
- **bills**(bill_id PK AUTOINCREMENT, flat_id FK, billing_month, maintenance_fee, water_charges, penalty, total_due) - UNIQUE(flat_id, billing_month)
- **receipts**(receipt_no PK AUTOINCREMENT, bill_id FK, payment_date, amount_paid, mode)

## Modern UI
- Navy header banner with the live date, teal accent strip, card-style panels
- Four summary cards: Total Billed, Collected, Outstanding, Pending Bills (update live)
- Colour-coded buttons (Add, Update, Delete, Reminder) with hover effects
- Ledger rows tinted by status: green = Paid, amber = Partial, red = Unpaid, with icons
- Amounts in rupees, zebra-striped flats table, status bar showing action feedback

## Features
- **Manage Flats tab:** add, update, delete flats; live search by owner, flat or block.
- **Monthly Ledger tab:**
  - Tower/Block and Flat Number comboboxes (flat list filters by block).
  - Generate, update, delete bills (total = maintenance + water + penalty).
  - Treeview ledger showing Flat, Owner, Amount Due and Status (Paid / Partial / Unpaid).
  - Record Payment creates a receipt; partial payments allowed, overpayment blocked.
  - View Defaulters filters bills with outstanding dues.
  - Send Reminder builds messages for the selected bill or all defaulters (simulated; saved to `reminders.log`).

## Rubric coverage
- **GUI:** `grid()`/`pack()` layout, ttk.Notebook, Combobox, Treeview, Buttons, messagebox.
- **Schema and connection:** AUTOINCREMENT keys, FK/UNIQUE/CHECK constraints, `sqlite3.connect`, cursor opened and closed per call, `commit()`/`rollback()`.
- **CRUD and SQL safety:** insert, search/fetch, update, delete; every query uses `?` placeholders.
- **Validation:** empty fields, `ValueError` for numbers, regex for phone/month/date, `sqlite3.IntegrityError`/`sqlite3.Error`, messagebox alerts.
- **Event bindings:** `<<TreeviewSelect>>`, `<<ComboboxSelected>>`, `<KeyRelease>`, `<Return>`, `WM_DELETE_WINDOW`.
