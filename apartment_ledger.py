"""
Apartment Maintenance & Utility Bill Ledger (Property Management)
MCA III Semester - Python Mini-Project

Tech: Tkinter / ttk (GUI) + sqlite3 (database)
Tables: flats, bills, receipts   (all with AUTOINCREMENT primary keys)
Run   : python apartment_ledger.py
"""

import re
import sqlite3
import tkinter as tk
from datetime import date
from tkinter import ttk, messagebox, font as tkfont

DB_NAME = "apartment_ledger.db"
PAY_MODES = ["Cash", "UPI", "Card", "Cheque", "Bank Transfer"]


# ----------------------------------------------------------------------
# DATABASE LAYER
# ----------------------------------------------------------------------
class Database:
    """Owns the sqlite3 connection. Every statement is parameterized ('?')."""

    def __init__(self, path=DB_NAME):
        self.conn = sqlite3.connect(path)
        self.conn.execute("PRAGMA foreign_keys = ON")  # enforce FK constraints
        self.create_tables()

    def create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS flats (
                flat_id    INTEGER PRIMARY KEY AUTOINCREMENT,
                flat_no    TEXT    NOT NULL,
                block      TEXT    NOT NULL,
                owner_name TEXT    NOT NULL,
                phone      TEXT    NOT NULL,
                area_sqft  REAL    NOT NULL CHECK (area_sqft > 0),
                UNIQUE (block, flat_no)
            );

            CREATE TABLE IF NOT EXISTS bills (
                bill_id         INTEGER PRIMARY KEY AUTOINCREMENT,
                flat_id         INTEGER NOT NULL
                                REFERENCES flats(flat_id) ON DELETE CASCADE,
                billing_month   TEXT    NOT NULL,           -- 'YYYY-MM'
                maintenance_fee REAL    NOT NULL CHECK (maintenance_fee >= 0),
                water_charges   REAL    NOT NULL CHECK (water_charges >= 0),
                penalty         REAL    NOT NULL DEFAULT 0 CHECK (penalty >= 0),
                total_due       REAL    NOT NULL,
                UNIQUE (flat_id, billing_month)
            );

            CREATE TABLE IF NOT EXISTS receipts (
                receipt_no   INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_id      INTEGER NOT NULL
                             REFERENCES bills(bill_id) ON DELETE CASCADE,
                payment_date TEXT    NOT NULL,
                amount_paid  REAL    NOT NULL CHECK (amount_paid > 0),
                mode         TEXT    NOT NULL
            );
        """)
        self.conn.commit()

    def execute(self, sql, params=()):
        """INSERT / UPDATE / DELETE. Commits on success, rolls back on error."""
        cur = self.conn.cursor()
        try:
            cur.execute(sql, params)
            self.conn.commit()
            return cur.lastrowid
        except sqlite3.Error:
            self.conn.rollback()
            raise
        finally:
            cur.close()  # cursor lifecycle

    def query(self, sql, params=()):
        """SELECT -> list of rows."""
        cur = self.conn.cursor()
        try:
            cur.execute(sql, params)
            return cur.fetchall()
        finally:
            cur.close()

    def close(self):
        self.conn.close()


# ----------------------------------------------------------------------
# GUI LAYER
# ----------------------------------------------------------------------
# Colour palette
NAVY = "#14213D"      # header, table headings
TEAL = "#1F7A8C"      # primary accent
TEAL_D = "#175F6E"
GREEN = "#2F9E6E"
GREEN_D = "#237852"
AMBER = "#E39A1B"
AMBER_D = "#B87A10"
RED = "#C8453B"
RED_D = "#9F332B"
GHOST = "#E3E9F0"
GHOST_D = "#D0D9E3"
BG = "#EEF2F6"        # page background
CARD = "#FFFFFF"
INK = "#1F2937"       # main text
MUTED = "#5B6676"     # secondary text
LINE = "#D5DCE5"

ROW_PAID = "#E5F5EC"
ROW_PART = "#FFF3D9"
ROW_UNPAID = "#FCE7E5"
ROW_ALT = "#F6F9FC"


def pick_font():
    """Pick the nicest installed UI font."""
    available = set(tkfont.families())
    for name in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Ubuntu",
                 "Noto Sans", "DejaVu Sans", "Arial"):
        if name in available:
            return name
    return "TkDefaultFont"


def rupee(x):
    return f"\u20b9{x:,.2f}"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Apartment Maintenance & Utility Bill Ledger")
        self.geometry("1180x760")
        self.minsize(1050, 700)
        self.configure(bg=BG)

        self.db = Database()
        self.selected_flat_id = None
        self.selected_bill_id = None
        self.defaulter_mode = False

        self.FONT = pick_font()
        self.setup_styles()
        self.build_header()

        self.build_status_bar()          # packed first so it always stays visible

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=16, pady=(12, 0))
        self.ledger_tab = ttk.Frame(nb, style="Page.TFrame", padding=(0, 12, 0, 0))
        self.flats_tab = ttk.Frame(nb, style="Page.TFrame", padding=(0, 12, 0, 0))
        nb.add(self.ledger_tab, text="  Monthly Ledger  ")
        nb.add(self.flats_tab, text="  Manage Flats  ")

        self.build_flats_tab()
        self.build_ledger_tab()

        self.refresh_flats()
        self.refresh_block_combo()
        self.refresh_ledger()
        self.say("Ready. Select a bill row to record a payment.")

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------------
    # THEME
    # ------------------------------------------------------------------
    def setup_styles(self):
        F = self.FONT
        s = ttk.Style(self)
        s.theme_use("clam")
        self.option_add("*TCombobox*Listbox.font", (F, 10))
        self.option_add("*TCombobox*Listbox.selectBackground", TEAL)
        self.option_add("*TCombobox*Listbox.selectForeground", "white")

        s.configure(".", font=(F, 10), background=BG, foreground=INK)
        s.configure("Page.TFrame", background=BG)
        s.configure("Card.TFrame", background=CARD)

        # Notebook tabs
        s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
        s.configure("TNotebook.Tab", font=(F, 11, "bold"), padding=(18, 9),
                    background=GHOST, foreground=MUTED, borderwidth=0)
        s.map("TNotebook.Tab",
              background=[("selected", TEAL), ("active", GHOST_D)],
              foreground=[("selected", "white")])

        # Cards (LabelFrame)
        s.configure("Card.TLabelframe", background=CARD, bordercolor=LINE,
                    lightcolor=CARD, darkcolor=CARD, borderwidth=1, relief="solid")
        s.configure("Card.TLabelframe.Label", background=CARD, foreground=NAVY,
                    font=(F, 11, "bold"))
        s.configure("Card.TLabel", background=CARD, foreground=MUTED, font=(F, 10))

        # Inputs
        s.configure("TEntry", fieldbackground="white", bordercolor=LINE,
                    lightcolor=LINE, darkcolor=LINE, padding=6, foreground=INK)
        s.map("TEntry", bordercolor=[("focus", TEAL)], lightcolor=[("focus", TEAL)],
              darkcolor=[("focus", TEAL)])
        s.configure("TCombobox", fieldbackground="white", background=GHOST,
                    bordercolor=LINE, lightcolor=LINE, darkcolor=LINE,
                    arrowcolor=NAVY, padding=5, foreground=INK)
        s.map("TCombobox", fieldbackground=[("readonly", "white")],
              bordercolor=[("focus", TEAL)], foreground=[("readonly", INK)],
              selectbackground=[("readonly", "white")],
              selectforeground=[("readonly", INK)])

        # Buttons
        s.configure("TButton", font=(F, 10, "bold"), padding=(14, 8),
                    borderwidth=0, relief="flat", focuscolor=GHOST)
        palette = {
            "Accent": (TEAL, TEAL_D, "white"),
            "Success": (GREEN, GREEN_D, "white"),
            "Warn": (AMBER, AMBER_D, "white"),
            "Danger": (RED, RED_D, "white"),
            "Ghost": (GHOST, GHOST_D, NAVY),
        }
        for name, (bg, hover, fg) in palette.items():
            st = f"{name}.TButton"
            s.configure(st, background=bg, foreground=fg, bordercolor=bg,
                        lightcolor=bg, darkcolor=bg, focuscolor=bg)
            s.map(st, background=[("pressed", hover), ("active", hover)],
                  bordercolor=[("pressed", hover), ("active", hover)],
                  lightcolor=[("pressed", hover), ("active", hover)],
                  darkcolor=[("pressed", hover), ("active", hover)])

        # Treeview
        s.configure("Treeview", font=(F, 10), rowheight=32, background="white",
                    fieldbackground="white", foreground=INK, borderwidth=0)
        s.configure("Treeview.Heading", font=(F, 10, "bold"), background=NAVY,
                    foreground="white", padding=(8, 9), relief="flat", borderwidth=0)
        s.map("Treeview.Heading", background=[("active", TEAL_D)])
        s.map("Treeview", background=[("selected", "#BFE3EA")],
              foreground=[("selected", NAVY)])
        # work-around so tag colours do not hide the selection colour
        fixed = lambda opt: [e for e in s.map("Treeview", query_opt=opt)
                             if e[:2] != ("!disabled", "!selected")]
        s.map("Treeview", foreground=fixed("foreground"), background=fixed("background"))

        s.configure("Vertical.TScrollbar", background=GHOST, troughcolor=BG,
                    bordercolor=BG, arrowcolor=NAVY, relief="flat")

    # ------------------------------------------------------------------
    # SMALL UI HELPERS
    # ------------------------------------------------------------------
    def btn(self, parent, text, command, style="Accent"):
        return ttk.Button(parent, text=text, command=command,
                          style=f"{style}.TButton", cursor="hand2")

    def lbl(self, parent, text):
        return ttk.Label(parent, text=text, style="Card.TLabel")

    def card(self, parent, title, **pack):
        box = ttk.LabelFrame(parent, text=f" {title} ", style="Card.TLabelframe",
                             padding=(14, 8, 14, 12))
        return box

    def make_tree(self, parent, columns, heads, widths, height):
        """Treeview + scrollbar inside a white frame."""
        wrap = ttk.Frame(parent, style="Card.TFrame")
        tree = ttk.Treeview(wrap, columns=columns, show="headings", height=height)
        for col, head, w in zip(columns, heads, widths):
            tree.heading(col, text=head)
            tree.column(col, width=w, anchor="center", minwidth=50)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return wrap, tree

    def say(self, text):
        self.status.set(f"  {text}")

    # ------------------------------------------------------------------
    # HEADER & STATUS BAR
    # ------------------------------------------------------------------
    def build_header(self):
        hdr = tk.Frame(self, bg=NAVY)
        hdr.pack(fill="x")
        left = tk.Frame(hdr, bg=NAVY)
        left.pack(side="left", padx=22, pady=14)
        tk.Label(left, text="\u2302  Apartment Maintenance & Utility Bill Ledger",
                 bg=NAVY, fg="white", font=(self.FONT, 18, "bold")).pack(anchor="w")
        tk.Label(left, text="Property management: monthly bills, receipts and defaulters",
                 bg=NAVY, fg="#A9B8D0", font=(self.FONT, 10)).pack(anchor="w", pady=(2, 0))
        right = tk.Frame(hdr, bg=NAVY)
        right.pack(side="right", padx=22)
        tk.Label(right, text=date.today().strftime("%A"), bg=NAVY, fg="#A9B8D0",
                 font=(self.FONT, 10)).pack(anchor="e")
        tk.Label(right, text=date.today().strftime("%d %B %Y"), bg=NAVY, fg="white",
                 font=(self.FONT, 13, "bold")).pack(anchor="e")
        tk.Frame(self, bg=TEAL, height=4).pack(fill="x")   # accent strip

    def build_status_bar(self):
        self.status = tk.StringVar()
        bar = tk.Label(self, textvariable=self.status, anchor="w", bg=GHOST,
                       fg=MUTED, font=(self.FONT, 9), pady=6)
        bar.pack(side="bottom", fill="x")

    # ==================================================================
    # TAB : MANAGE FLATS  (CRUD on `flats`)
    # ==================================================================
    def build_flats_tab(self):
        f = self.flats_tab
        form = self.card(f, "Flat Details")
        form.pack(fill="x")

        self.f_block = tk.StringVar()
        self.f_no = tk.StringVar()
        self.f_owner = tk.StringVar()
        self.f_phone = tk.StringVar()
        self.f_area = tk.StringVar()

        fields = [("Tower/Block", self.f_block), ("Flat No", self.f_no),
                  ("Owner Name", self.f_owner), ("Phone (10 digits)", self.f_phone),
                  ("Area (sq.ft)", self.f_area)]
        for i, (text, var) in enumerate(fields):
            r, c = divmod(i, 3)
            self.lbl(form, text).grid(row=r * 2, column=c, sticky="w",
                                      padx=(6, 6), pady=(6, 0))
            ttk.Entry(form, textvariable=var, width=26).grid(
                row=r * 2 + 1, column=c, sticky="ew", padx=6, pady=(2, 6))
        for c in range(3):
            form.columnconfigure(c, weight=1)

        btns = ttk.Frame(form, style="Card.TFrame")
        btns.grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0), padx=4)
        self.btn(btns, "\uff0b  Add Flat", self.add_flat, "Accent").pack(side="left", padx=4)
        self.btn(btns, "\u270e  Update", self.update_flat, "Success").pack(side="left", padx=4)
        self.btn(btns, "\u2716  Delete", self.delete_flat, "Danger").pack(side="left", padx=4)
        self.btn(btns, "Clear", self.clear_flat_form, "Ghost").pack(side="left", padx=4)

        # search bar
        sbar = ttk.Frame(f, style="Page.TFrame")
        sbar.pack(fill="x", pady=(14, 6))
        ttk.Label(sbar, text="\u26b2  Search owner / flat / block:", background=BG,
                  foreground=MUTED).pack(side="left")
        self.flat_search = tk.StringVar()
        e = ttk.Entry(sbar, textvariable=self.flat_search, width=34)
        e.pack(side="left", padx=8)
        e.bind("<KeyRelease>", lambda _e: self.refresh_flats())   # live search

        wrap, self.flat_tree = self.make_tree(
            f, ("id", "block", "flat_no", "owner", "phone", "area"),
            ("ID", "Block", "Flat No", "Owner", "Phone", "Area (sq.ft)"),
            (60, 100, 100, 300, 160, 130), 10)
        wrap.pack(fill="both", expand=True)
        self.flat_tree.tag_configure("alt", background=ROW_ALT)
        self.flat_tree.bind("<<TreeviewSelect>>", self.on_flat_select)

    def validate_flat_form(self):
        block = self.f_block.get().strip()
        no = self.f_no.get().strip()
        owner = self.f_owner.get().strip()
        phone = self.f_phone.get().strip()
        area_txt = self.f_area.get().strip()

        if not all([block, no, owner, phone, area_txt]):
            messagebox.showwarning("Missing Data", "All flat fields are required.")
            return None
        if not re.fullmatch(r"\d{10}", phone):
            messagebox.showwarning("Invalid Phone", "Phone must be exactly 10 digits.")
            return None
        try:
            area = float(area_txt)
            if area <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Area", "Area must be a positive number.")
            return None
        return block.upper(), no, owner, phone, area

    def add_flat(self):
        data = self.validate_flat_form()
        if not data:
            return
        block, no, owner, phone, area = data
        try:
            self.db.execute(
                "INSERT INTO flats (flat_no, block, owner_name, phone, area_sqft) "
                "VALUES (?, ?, ?, ?, ?)", (no, block, owner, phone, area))
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate", f"Flat {block}-{no} already exists.")
            return
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", str(e))
            return
        messagebox.showinfo("Success", f"Flat {block}-{no} added.")
        self.say(f"Flat {block}-{no} added.")
        self.clear_flat_form()
        self.after_flat_change()

    def update_flat(self):
        if self.selected_flat_id is None:
            messagebox.showwarning("No Selection", "Select a flat from the table first.")
            return
        data = self.validate_flat_form()
        if not data:
            return
        block, no, owner, phone, area = data
        try:
            self.db.execute(
                "UPDATE flats SET flat_no=?, block=?, owner_name=?, phone=?, area_sqft=? "
                "WHERE flat_id=?", (no, block, owner, phone, area, self.selected_flat_id))
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate", f"Flat {block}-{no} already exists.")
            return
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", str(e))
            return
        messagebox.showinfo("Success", "Flat updated.")
        self.say(f"Flat {block}-{no} updated.")
        self.clear_flat_form()
        self.after_flat_change()

    def delete_flat(self):
        if self.selected_flat_id is None:
            messagebox.showwarning("No Selection", "Select a flat from the table first.")
            return
        if not messagebox.askyesno(
                "Confirm Delete",
                "Delete this flat along with ALL its bills and receipts?"):
            return
        try:
            self.db.execute("DELETE FROM flats WHERE flat_id=?", (self.selected_flat_id,))
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", str(e))
            return
        self.say("Flat deleted.")
        self.clear_flat_form()
        self.after_flat_change()

    def clear_flat_form(self):
        for v in (self.f_block, self.f_no, self.f_owner, self.f_phone, self.f_area):
            v.set("")
        self.selected_flat_id = None
        self.flat_tree.selection_remove(self.flat_tree.selection())

    def on_flat_select(self, _event=None):
        sel = self.flat_tree.selection()
        if not sel:
            return
        fid, block, no, owner, phone, area = self.flat_tree.item(sel[0], "values")
        self.selected_flat_id = int(fid)
        self.f_block.set(block)
        self.f_no.set(no)
        self.f_owner.set(owner)
        self.f_phone.set(phone)
        self.f_area.set(area)

    def refresh_flats(self):
        term = f"%{self.flat_search.get().strip()}%" if hasattr(self, "flat_search") else "%%"
        rows = self.db.query(
            "SELECT flat_id, block, flat_no, owner_name, phone, area_sqft FROM flats "
            "WHERE owner_name LIKE ? OR flat_no LIKE ? OR block LIKE ? "
            "ORDER BY block, flat_no", (term, term, term))
        self.flat_tree.delete(*self.flat_tree.get_children())
        for i, r in enumerate(rows):
            self.flat_tree.insert("", "end", values=r, tags=("alt",) if i % 2 else ())

    def after_flat_change(self):
        self.refresh_flats()
        self.refresh_block_combo()
        self.refresh_ledger()

    # ==================================================================
    # TAB : MONTHLY LEDGER  (bills + receipts)
    # ==================================================================
    def build_ledger_tab(self):
        f = self.ledger_tab

        # ---- summary cards
        stats = ttk.Frame(f, style="Page.TFrame")
        stats.pack(fill="x", pady=(0, 12))
        self.stat_vars = {}
        specs = [("billed", "Total Billed", TEAL), ("collected", "Collected", GREEN),
                 ("outstanding", "Outstanding", RED), ("pending", "Pending Bills", AMBER)]
        for i, (key, title, colour) in enumerate(specs):
            stats.columnconfigure(i, weight=1, uniform="stat")
            box = tk.Frame(stats, bg=CARD, highlightbackground=LINE, highlightthickness=1)
            box.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 10, 0))
            tk.Frame(box, bg=colour, width=6).pack(side="left", fill="y")
            inner = tk.Frame(box, bg=CARD)
            inner.pack(side="left", padx=14, pady=10)
            tk.Label(inner, text=title, bg=CARD, fg=MUTED,
                     font=(self.FONT, 10)).pack(anchor="w")
            var = tk.StringVar(value="-")
            tk.Label(inner, textvariable=var, bg=CARD, fg=INK,
                     font=(self.FONT, 17, "bold")).pack(anchor="w")
            self.stat_vars[key] = var

        # ---- bill form card
        form = self.card(f, "Generate / Edit Bill")
        form.pack(fill="x")

        self.b_block = tk.StringVar()
        self.b_flat = tk.StringVar()
        self.b_month = tk.StringVar(value=date.today().strftime("%Y-%m"))
        self.b_maint = tk.StringVar()
        self.b_water = tk.StringVar()
        self.b_penalty = tk.StringVar(value="0")

        for c in range(6):
            form.columnconfigure(c, weight=1, uniform="bf")

        self.lbl(form, "Tower/Block").grid(row=0, column=0, sticky="w", padx=6)
        self.block_combo = ttk.Combobox(form, textvariable=self.b_block,
                                        state="readonly", width=14)
        self.block_combo.grid(row=1, column=0, sticky="ew", padx=6, pady=(2, 8))
        self.block_combo.bind("<<ComboboxSelected>>", self.on_block_selected)

        self.lbl(form, "Flat Number").grid(row=0, column=1, sticky="w", padx=6)
        self.flat_combo = ttk.Combobox(form, textvariable=self.b_flat,
                                       state="readonly", width=14)
        self.flat_combo.grid(row=1, column=1, sticky="ew", padx=6, pady=(2, 8))
        self.flat_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_ledger())

        self.lbl(form, "Month (YYYY-MM)").grid(row=0, column=2, sticky="w", padx=6)
        m = ttk.Entry(form, textvariable=self.b_month, width=14)
        m.grid(row=1, column=2, sticky="ew", padx=6, pady=(2, 8))
        m.bind("<Return>", lambda _e: self.refresh_ledger())

        self.lbl(form, "Maintenance Fee (\u20b9)").grid(row=0, column=3, sticky="w", padx=6)
        ttk.Entry(form, textvariable=self.b_maint, width=14).grid(
            row=1, column=3, sticky="ew", padx=6, pady=(2, 8))
        self.lbl(form, "Water Charges (\u20b9)").grid(row=0, column=4, sticky="w", padx=6)
        ttk.Entry(form, textvariable=self.b_water, width=14).grid(
            row=1, column=4, sticky="ew", padx=6, pady=(2, 8))
        self.lbl(form, "Penalty (\u20b9)").grid(row=0, column=5, sticky="w", padx=6)
        ttk.Entry(form, textvariable=self.b_penalty, width=14).grid(
            row=1, column=5, sticky="ew", padx=6, pady=(2, 8))

        bb = ttk.Frame(form, style="Card.TFrame")
        bb.grid(row=2, column=0, columnspan=6, sticky="w", padx=2)
        self.btn(bb, "\uff0b  Generate Bill", self.add_bill, "Accent").pack(side="left", padx=4)
        self.btn(bb, "\u270e  Update Bill", self.update_bill, "Success").pack(side="left", padx=4)
        self.btn(bb, "\u2716  Delete Bill", self.delete_bill, "Danger").pack(side="left", padx=4)
        self.btn(bb, "\u27f3  Show Ledger", self.show_all, "Ghost").pack(side="left", padx=4)

        # ---- ledger table
        title = tk.Frame(f, bg=BG)
        title.pack(fill="x", pady=(10, 4))
        tk.Label(title, text="Monthly Ledger", bg=BG, fg=NAVY,
                 font=(self.FONT, 12, "bold")).pack(side="left")
        self.mode_label = tk.Label(title, text="", bg=BG, fg=RED,
                                   font=(self.FONT, 10, "bold"))
        self.mode_label.pack(side="left", padx=12)
        legend = tk.Frame(title, bg=BG)
        legend.pack(side="right")
        for text, colour in (("Paid", GREEN), ("Partial", AMBER), ("Unpaid", RED)):
            tk.Label(legend, text="\u25cf", bg=BG, fg=colour).pack(side="left", padx=(10, 2))
            tk.Label(legend, text=text, bg=BG, fg=MUTED,
                     font=(self.FONT, 9)).pack(side="left")

        wrap, self.tree = self.make_tree(
            f, ("bill", "flat", "owner", "month", "total", "paid", "due", "status"),
            ("Bill #", "Flat", "Owner", "Month", "Total Billed", "Paid",
             "Amount Due", "Status"),
            (70, 100, 230, 100, 130, 130, 130, 110), 3)
        wrap.pack(fill="both", expand=True)
        self.tree.tag_configure("Paid", background=ROW_PAID)
        self.tree.tag_configure("Partial", background=ROW_PART)
        self.tree.tag_configure("Unpaid", background=ROW_UNPAID)
        self.tree.bind("<<TreeviewSelect>>", self.on_bill_select)

        # ---- payment / actions card
        pay = self.card(f, "Payments & Reminders")
        pay.pack(fill="x", pady=(10, 10))
        self.p_amount = tk.StringVar()
        self.p_mode = tk.StringVar(value=PAY_MODES[0])
        self.p_date = tk.StringVar(value=date.today().isoformat())

        self.lbl(pay, "Amount Paid (\u20b9)").grid(row=0, column=0, sticky="w", padx=6)
        ttk.Entry(pay, textvariable=self.p_amount, width=16).grid(
            row=1, column=0, sticky="ew", padx=6, pady=(2, 0))
        self.lbl(pay, "Payment Mode").grid(row=0, column=1, sticky="w", padx=6)
        ttk.Combobox(pay, textvariable=self.p_mode, values=PAY_MODES,
                     state="readonly", width=16).grid(
            row=1, column=1, sticky="ew", padx=6, pady=(2, 0))
        self.lbl(pay, "Date (YYYY-MM-DD)").grid(row=0, column=2, sticky="w", padx=6)
        ttk.Entry(pay, textvariable=self.p_date, width=16).grid(
            row=1, column=2, sticky="ew", padx=6, pady=(2, 0))
        for c in range(3):
            pay.columnconfigure(c, weight=1, uniform="pf")

        acts = ttk.Frame(pay, style="Card.TFrame")
        acts.grid(row=0, column=3, rowspan=2, sticky="e", padx=(16, 0))
        self.btn(acts, "\u2714  Record Payment", self.record_payment, "Success").pack(
            side="left", padx=4)
        self.btn(acts, "\u2709  Send Reminder", self.send_reminder, "Warn").pack(
            side="left", padx=4)
        self.btn(acts, "\u26a0  View Defaulters", self.view_defaulters, "Danger").pack(
            side="left", padx=4)

    # ---------- combobox helpers
    def refresh_block_combo(self):
        blocks = [r[0] for r in self.db.query(
            "SELECT DISTINCT block FROM flats ORDER BY block")]
        self.block_combo["values"] = blocks
        if self.b_block.get() not in blocks:
            self.b_block.set("")
            self.b_flat.set("")
            self.flat_combo["values"] = []
        else:
            self.on_block_selected(refresh=False)

    def on_block_selected(self, _event=None, refresh=True):
        flats = [r[0] for r in self.db.query(
            "SELECT flat_no FROM flats WHERE block=? ORDER BY flat_no",
            (self.b_block.get(),))]
        self.flat_combo["values"] = flats
        if self.b_flat.get() not in flats:
            self.b_flat.set("")
        if refresh:
            self.refresh_ledger()

    def current_flat_id(self):
        row = self.db.query("SELECT flat_id FROM flats WHERE block=? AND flat_no=?",
                            (self.b_block.get(), self.b_flat.get()))
        return row[0][0] if row else None

    # ---------- validation
    def read_bill_form(self):
        if not self.b_block.get() or not self.b_flat.get():
            messagebox.showwarning("Missing Data", "Select Tower/Block and Flat Number.")
            return None
        month = self.b_month.get().strip()
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            messagebox.showwarning("Invalid Month", "Use the format YYYY-MM (e.g. 2026-12).")
            return None
        if not self.b_maint.get().strip() or not self.b_water.get().strip():
            messagebox.showwarning("Missing Data", "Maintenance fee and water charges are required.")
            return None
        try:
            maint = float(self.b_maint.get())
            water = float(self.b_water.get())
            pen = float(self.b_penalty.get() or 0)
            if min(maint, water, pen) < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Amount",
                                 "Fees must be non-negative numbers.")
            return None
        return month, maint, water, pen

    # ---------- bill CRUD
    def add_bill(self):
        data = self.read_bill_form()
        if not data:
            return
        month, maint, water, pen = data
        fid = self.current_flat_id()
        try:
            self.db.execute(
                "INSERT INTO bills (flat_id, billing_month, maintenance_fee, "
                "water_charges, penalty, total_due) VALUES (?, ?, ?, ?, ?, ?)",
                (fid, month, maint, water, pen, maint + water + pen))
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate",
                                 "A bill for this flat and month already exists.")
            return
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", str(e))
            return
        messagebox.showinfo("Success", f"Bill generated. Total = {rupee(maint + water + pen)}")
        self.say(f"Bill generated for {self.b_block.get()}-{self.b_flat.get()} ({month}).")
        self.refresh_ledger()

    def update_bill(self):
        if self.selected_bill_id is None:
            messagebox.showwarning("No Selection", "Select a bill in the ledger first.")
            return
        data = self.read_bill_form()
        if not data:
            return
        month, maint, water, pen = data
        total = maint + water + pen
        paid = self.db.query("SELECT COALESCE(SUM(amount_paid),0) FROM receipts "
                             "WHERE bill_id=?", (self.selected_bill_id,))[0][0]
        if total < paid:
            messagebox.showerror("Invalid Update",
                                 f"New total ({rupee(total)}) is less than already paid ({rupee(paid)}).")
            return
        try:
            self.db.execute(
                "UPDATE bills SET billing_month=?, maintenance_fee=?, water_charges=?, "
                "penalty=?, total_due=? WHERE bill_id=?",
                (month, maint, water, pen, total, self.selected_bill_id))
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate",
                                 "A bill for this flat and month already exists.")
            return
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", str(e))
            return
        messagebox.showinfo("Success", "Bill updated.")
        self.say("Bill updated.")
        self.refresh_ledger()

    def delete_bill(self):
        if self.selected_bill_id is None:
            messagebox.showwarning("No Selection", "Select a bill in the ledger first.")
            return
        if not messagebox.askyesno("Confirm Delete",
                                   "Delete this bill and its receipts?"):
            return
        try:
            self.db.execute("DELETE FROM bills WHERE bill_id=?", (self.selected_bill_id,))
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", str(e))
            return
        self.selected_bill_id = None
        self.say("Bill deleted.")
        self.refresh_ledger()

    # ---------- payments
    def record_payment(self):
        if self.selected_bill_id is None:
            messagebox.showwarning("No Selection", "Select a bill in the ledger first.")
            return
        if not self.p_amount.get().strip():
            messagebox.showwarning("Missing Data", "Enter the amount paid.")
            return
        try:
            amt = float(self.p_amount.get())
            if amt <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Amount", "Amount must be a positive number.")
            return
        pdate = self.p_date.get().strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", pdate):
            messagebox.showwarning("Invalid Date", "Use the format YYYY-MM-DD.")
            return
        try:
            date.fromisoformat(pdate)
        except ValueError:
            messagebox.showwarning("Invalid Date", "That date does not exist.")
            return

        total, paid = self.db.query(
            "SELECT b.total_due, COALESCE(SUM(r.amount_paid),0) FROM bills b "
            "LEFT JOIN receipts r ON r.bill_id=b.bill_id WHERE b.bill_id=? "
            "GROUP BY b.bill_id", (self.selected_bill_id,))[0]
        balance = total - paid
        if amt > balance + 1e-9:
            messagebox.showerror("Overpayment",
                                 f"Amount exceeds the balance due ({rupee(balance)}).")
            return
        try:
            rno = self.db.execute(
                "INSERT INTO receipts (bill_id, payment_date, amount_paid, mode) "
                "VALUES (?, ?, ?, ?)", (self.selected_bill_id, pdate, amt, self.p_mode.get()))
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", str(e))
            return
        messagebox.showinfo("Payment Recorded",
                            f"Receipt No: {rno}\nAmount: {rupee(amt)} ({self.p_mode.get()})")
        self.say(f"Receipt #{rno} recorded: {rupee(amt)} via {self.p_mode.get()}.")
        self.p_amount.set("")
        self.refresh_ledger()

    # ---------- defaulters & reminders
    DEFAULTER_SQL = (
        "SELECT f.block, f.flat_no, f.owner_name, f.phone, b.billing_month, "
        "b.total_due - COALESCE(SUM(r.amount_paid),0) AS balance "
        "FROM bills b JOIN flats f ON f.flat_id=b.flat_id "
        "LEFT JOIN receipts r ON r.bill_id=b.bill_id "
        "GROUP BY b.bill_id HAVING balance > 0.009 "
        "ORDER BY f.block, f.flat_no, b.billing_month")

    def view_defaulters(self):
        self.defaulter_mode = True
        self.refresh_ledger()
        rows = self.db.query(self.DEFAULTER_SQL)
        if not rows:
            messagebox.showinfo("Defaulters", "No outstanding dues. Everyone has paid!")
        else:
            total = sum(r[5] for r in rows)
            messagebox.showinfo(
                "Defaulters",
                f"{len(rows)} unpaid bill(s) across "
                f"{len({(r[0], r[1]) for r in rows})} flat(s).\n"
                f"Total outstanding: {rupee(total)}")

    def send_reminder(self):
        """Simulated SMS/e-mail: builds the message, logs it, shows it."""
        if self.selected_bill_id is not None:
            rows = self.db.query(
                "SELECT f.block, f.flat_no, f.owner_name, f.phone, b.billing_month, "
                "b.total_due - COALESCE(SUM(r.amount_paid),0) AS balance "
                "FROM bills b JOIN flats f ON f.flat_id=b.flat_id "
                "LEFT JOIN receipts r ON r.bill_id=b.bill_id "
                "WHERE b.bill_id=? GROUP BY b.bill_id", (self.selected_bill_id,))
            rows = [r for r in rows if r[5] > 0.009]
            if not rows:
                messagebox.showinfo("Reminder", "Selected bill is already fully paid.")
                return
        else:
            rows = self.db.query(self.DEFAULTER_SQL)
            if not rows:
                messagebox.showinfo("Reminder", "No defaulters to remind.")
                return
            if not messagebox.askyesno(
                    "Send to All",
                    f"No bill selected. Send reminders to all {len(rows)} unpaid bills?"):
                return

        lines = [f"To {r[3]}: Dear {r[2]}, Flat {r[0]}-{r[1]} has {rupee(r[5])} pending "
                 f"for {r[4]}. Please pay at the earliest." for r in rows]
        try:
            with open("reminders.log", "a", encoding="utf-8") as fh:
                for ln in lines:
                    fh.write(f"{date.today()} | {ln}\n")
        except OSError as e:
            messagebox.showerror("File Error", f"Could not write reminders.log:\n{e}")
            return
        preview = "\n\n".join(lines[:3])
        extra = f"\n\n...and {len(lines) - 3} more." if len(lines) > 3 else ""
        messagebox.showinfo("Reminder Sent", f"{len(lines)} reminder(s) sent "
                            f"(saved to reminders.log):\n\n{preview}{extra}")
        self.say(f"{len(lines)} reminder(s) sent.")

    # ---------- ledger display
    def show_all(self):
        self.defaulter_mode = False
        self.refresh_ledger()

    def refresh_ledger(self):
        sql = ("SELECT b.bill_id, f.block || '-' || f.flat_no, f.owner_name, "
               "b.billing_month, b.total_due, COALESCE(SUM(r.amount_paid),0) AS paid "
               "FROM bills b JOIN flats f ON f.flat_id=b.flat_id "
               "LEFT JOIN receipts r ON r.bill_id=b.bill_id WHERE 1=1 ")
        params = []
        month = self.b_month.get().strip()
        if not self.defaulter_mode and re.fullmatch(r"\d{4}-\d{2}", month):
            sql += "AND b.billing_month=? "
            params.append(month)
        if self.b_block.get():
            sql += "AND f.block=? "
            params.append(self.b_block.get())
        if self.b_flat.get():
            sql += "AND f.flat_no=? "
            params.append(self.b_flat.get())
        sql += "GROUP BY b.bill_id ORDER BY f.block, f.flat_no, b.billing_month"

        rows = self.db.query(sql, tuple(params))
        self.tree.delete(*self.tree.get_children())
        billed = collected = 0.0
        pending = 0
        icons = {"Paid": "\u25cf Paid", "Partial": "\u25d0 Partial", "Unpaid": "\u25cb Unpaid"}
        for bid, flat, owner, mon, total, paid in rows:
            due = total - paid
            status = "Paid" if due <= 0.009 else ("Partial" if paid > 0 else "Unpaid")
            if self.defaulter_mode and status == "Paid":
                continue
            billed += total
            collected += paid
            if status != "Paid":
                pending += 1
            self.tree.insert("", "end", tags=(status,), values=(
                bid, flat, owner, mon, rupee(total), rupee(paid),
                rupee(max(due, 0)), icons[status]))

        self.stat_vars["billed"].set(rupee(billed))
        self.stat_vars["collected"].set(rupee(collected))
        self.stat_vars["outstanding"].set(rupee(billed - collected))
        self.stat_vars["pending"].set(str(pending))
        self.mode_label.config(text="\u2022 Showing defaulters only" if self.defaulter_mode else "")
        self.selected_bill_id = None

    def on_bill_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        bill_id = int(self.tree.item(sel[0], "values")[0])
        self.selected_bill_id = bill_id
        row = self.db.query(
            "SELECT f.block, f.flat_no, b.billing_month, b.maintenance_fee, "
            "b.water_charges, b.penalty FROM bills b JOIN flats f ON f.flat_id=b.flat_id "
            "WHERE b.bill_id=?", (bill_id,))
        if row:
            block, no, mon, maint, water, pen = row[0]
            self.b_block.set(block)
            self.on_block_selected(refresh=False)
            self.b_flat.set(no)
            self.b_month.set(mon)
            self.b_maint.set(maint)
            self.b_water.set(water)
            self.b_penalty.set(pen)
            self.say(f"Bill #{bill_id} selected. Record a payment or edit the amounts.")

    def on_close(self):
        self.db.close()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
