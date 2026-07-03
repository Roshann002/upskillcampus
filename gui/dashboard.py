"""
Dashboard — the main authenticated screen of the Password Manager.
Provides full CRUD for credentials, search, copy, backup/restore.
"""

import customtkinter as ctk
from tkinter import messagebox, filedialog, ttk
import pyperclip
import threading
import logging

from security.password_generator import PasswordGenerator
from utils.validators import (
    validate_website, validate_username,
    validate_password, validate_notes,
)
from gui.generator_window import GeneratorWindow
from backup.backup_manager import BackupManager

logger = logging.getLogger(__name__)

# ── Colours ────────────────────────────────────────────────────────────────────
BG        = "#1a1a2e"
PANEL     = "#16213e"
ACCENT    = "#0f3460"
HIGHLIGHT = "#e94560"
TEXT      = "#eaeaea"
SUBTEXT   = "#a0a0b0"
ENTRY_BG  = "#0d2137"
BTN_HOVER = "#c73652"
GREEN     = "#00C851"
ROW_ODD   = "#16213e"
ROW_EVEN  = "#1a2744"
SEL_COLOR = "#0f3460"


class Dashboard(ctk.CTkFrame):
    """Main credential management screen."""

    def __init__(self, master, db_manager, enc_manager, on_logout):
        super().__init__(master, fg_color=BG)
        self.db           = db_manager
        self.enc          = enc_manager
        self.on_logout    = on_logout
        self._generator   = PasswordGenerator()
        self._backup_mgr  = BackupManager()
        self._selected_id = None          # currently selected credential ID
        self._all_rows    = []            # cache of (id, website, username, enc_pw, notes)
        self._build_ui()
        self._refresh_table()

    # ══════════════════════════════════════════════════════════════════
    # UI construction
    # ══════════════════════════════════════════════════════════════════

    def _build_ui(self):
        self.pack(fill="both", expand=True)

        # ── Top bar ────────────────────────────────────────────────────
        topbar = ctk.CTkFrame(self, fg_color=PANEL, height=56, corner_radius=0)
        topbar.pack(fill="x", side="top")
        topbar.pack_propagate(False)

        ctk.CTkLabel(topbar, text="🔐 SecureVault",
                     font=("Segoe UI", 16, "bold"), text_color=TEXT).pack(side="left", padx=18)

        ctk.CTkButton(topbar, text="⏻ Lock", command=self._logout,
                      fg_color="transparent", hover_color=ACCENT,
                      text_color=SUBTEXT, font=("Segoe UI", 12),
                      width=80, height=32).pack(side="right", padx=12)

        ctk.CTkButton(topbar, text="↓ Import", command=self._import_backup,
                      fg_color="transparent", hover_color=ACCENT,
                      text_color=SUBTEXT, font=("Segoe UI", 12),
                      width=90, height=32).pack(side="right", padx=4)

        ctk.CTkButton(topbar, text="↑ Export", command=self._export_backup,
                      fg_color="transparent", hover_color=ACCENT,
                      text_color=SUBTEXT, font=("Segoe UI", 12),
                      width=90, height=32).pack(side="right", padx=4)

        ctk.CTkButton(topbar, text="🔑 Generator", command=self._open_generator,
                      fg_color=HIGHLIGHT, hover_color=BTN_HOVER,
                      text_color="white", font=("Segoe UI", 12, "bold"),
                      width=110, height=32).pack(side="right", padx=12)

        # ── Status bar ─────────────────────────────────────────────────
        self._status_var = ctk.StringVar()
        ctk.CTkLabel(topbar, textvariable=self._status_var,
                     font=("Segoe UI", 12), text_color=GREEN).pack(side="left", padx=12)

        # ── Main body ─────────────────────────────────────────────────
        body = ctk.CTkFrame(self, fg_color=BG)
        body.pack(fill="both", expand=True, padx=16, pady=12)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=0, minsize=320)
        body.grid_rowconfigure(1, weight=1)

        # Search bar
        search_frame = ctk.CTkFrame(body, fg_color=PANEL, corner_radius=10, height=48)
        search_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        search_frame.pack_propagate(False)

        ctk.CTkLabel(search_frame, text="🔍", font=("Segoe UI Emoji", 16)).pack(side="left", padx=(12, 4))
        self._search_var = ctk.StringVar()
        self._search_var.trace_add("write", lambda *_: self._on_search())
        ctk.CTkEntry(
            search_frame, textvariable=self._search_var,
            placeholder_text="Search by website or username…",
            fg_color="transparent", border_width=0,
            text_color=TEXT, font=("Segoe UI", 13), height=38,
        ).pack(fill="x", expand=True, side="left", padx=4)

        ctk.CTkButton(search_frame, text="✕", width=32, height=32,
                      fg_color="transparent", hover_color=ACCENT,
                      text_color=SUBTEXT, command=lambda: self._search_var.set("")
                      ).pack(side="right", padx=6)

        # ── Left: Credentials table ────────────────────────────────────
        table_frame = ctk.CTkFrame(body, fg_color=PANEL, corner_radius=10)
        table_frame.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        table_frame.grid_rowconfigure(1, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(table_frame, text="Saved Credentials",
                     font=("Segoe UI", 13, "bold"), text_color=TEXT).grid(
            row=0, column=0, padx=12, pady=(10, 4), sticky="w")

        self._count_var = ctk.StringVar()
        ctk.CTkLabel(table_frame, textvariable=self._count_var,
                     font=("Segoe UI", 11), text_color=SUBTEXT).grid(
            row=0, column=1, padx=12, pady=(10, 4), sticky="e")

        # Style the ttk.Treeview
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Vault.Treeview",
                        background=ROW_ODD, foreground=TEXT,
                        fieldbackground=ROW_ODD, rowheight=32,
                        font=("Segoe UI", 12), borderwidth=0)
        style.configure("Vault.Treeview.Heading",
                        background=ACCENT, foreground=TEXT,
                        font=("Segoe UI", 12, "bold"), relief="flat")
        style.map("Vault.Treeview",
                  background=[("selected", SEL_COLOR)],
                  foreground=[("selected", TEXT)])

        tree_scroll = ctk.CTkScrollbar(table_frame)
        tree_scroll.grid(row=1, column=1, sticky="ns", padx=(0, 4), pady=4)

        self._tree = ttk.Treeview(
            table_frame,
            columns=("website", "username", "updated"),
            show="headings",
            style="Vault.Treeview",
            yscrollcommand=tree_scroll.set,
            selectmode="browse",
        )
        tree_scroll.configure(command=self._tree.yview)

        self._tree.heading("website",  text="Website / App",  anchor="w")
        self._tree.heading("username", text="Username / Email", anchor="w")
        self._tree.heading("updated",  text="Last Updated",   anchor="w")
        self._tree.column("website",  width=200, minwidth=120, stretch=True)
        self._tree.column("username", width=190, minwidth=120, stretch=True)
        self._tree.column("updated",  width=130, minwidth=100, stretch=False)

        self._tree.tag_configure("odd",  background=ROW_ODD)
        self._tree.tag_configure("even", background=ROW_EVEN)

        self._tree.grid(row=1, column=0, sticky="nsew", padx=(8, 0), pady=(0, 8))
        self._tree.bind("<<TreeviewSelect>>", self._on_select)
        self._tree.bind("<Double-1>", lambda _e: self._view_password())

        # ── Right: Detail / form panel ─────────────────────────────────
        self._form_frame = ctk.CTkFrame(body, fg_color=PANEL, corner_radius=10)
        self._form_frame.grid(row=1, column=1, sticky="nsew")
        self._build_form()

    # ------------------------------------------------------------------
    # Form panel
    # ------------------------------------------------------------------

    def _build_form(self):
        f = self._form_frame
        for w in f.winfo_children():
            w.destroy()

        ctk.CTkLabel(f, text="Credential Details",
                     font=("Segoe UI", 13, "bold"), text_color=TEXT).pack(
            anchor="w", padx=14, pady=(14, 6))

        def field(label, var, show=""):
            ctk.CTkLabel(f, text=label, font=("Segoe UI", 11), text_color=SUBTEXT).pack(
                anchor="w", padx=14, pady=(6, 1))
            e = ctk.CTkEntry(f, textvariable=var, show=show,
                             fg_color=ENTRY_BG, border_color=ACCENT,
                             text_color=TEXT, font=("Segoe UI", 12), height=36)
            e.pack(fill="x", padx=14, pady=(0, 2))
            return e

        self._website_var  = ctk.StringVar()
        self._username_var = ctk.StringVar()
        self._pw_var       = ctk.StringVar()
        self._notes_var    = ctk.StringVar()

        field("Website / Application", self._website_var)
        field("Username / Email",      self._username_var)

        # Password row with generator button
        ctk.CTkLabel(f, text="Password", font=("Segoe UI", 11), text_color=SUBTEXT).pack(
            anchor="w", padx=14, pady=(6, 1))
        pw_row = ctk.CTkFrame(f, fg_color="transparent")
        pw_row.pack(fill="x", padx=14, pady=(0, 2))
        pw_row.grid_columnconfigure(0, weight=1)

        self._show_pw = ctk.BooleanVar(value=False)
        self._pw_entry = ctk.CTkEntry(
            pw_row, textvariable=self._pw_var, show="●",
            fg_color=ENTRY_BG, border_color=ACCENT,
            text_color=TEXT, font=("Courier New", 12), height=36)
        self._pw_entry.grid(row=0, column=0, sticky="ew")

        ctk.CTkButton(pw_row, text="👁", width=36, height=36,
                      fg_color=ACCENT, hover_color=HIGHLIGHT,
                      command=self._toggle_pw_visibility).grid(row=0, column=1, padx=(4, 0))
        ctk.CTkButton(pw_row, text="🔑", width=36, height=36,
                      fg_color=ACCENT, hover_color=HIGHLIGHT,
                      command=self._gen_for_form).grid(row=0, column=2, padx=(4, 0))

        # Strength bar
        self._form_strength = ctk.CTkProgressBar(f, height=6, corner_radius=3,
                                                  fg_color=ACCENT, progress_color=HIGHLIGHT)
        self._form_strength.pack(fill="x", padx=14, pady=(0, 2))
        self._form_strength.set(0)
        self._form_strength_label = ctk.CTkLabel(f, text="", font=("Segoe UI", 10),
                                                  text_color=SUBTEXT)
        self._form_strength_label.pack(anchor="e", padx=14)
        self._pw_var.trace_add("write", lambda *_: self._update_form_strength())

        # Notes
        ctk.CTkLabel(f, text="Notes (optional)", font=("Segoe UI", 11),
                     text_color=SUBTEXT).pack(anchor="w", padx=14, pady=(6, 1))
        self._notes_text = ctk.CTkTextbox(
            f, fg_color=ENTRY_BG, border_color=ACCENT,
            text_color=TEXT, font=("Segoe UI", 12), height=70)
        self._notes_text.pack(fill="x", padx=14, pady=(0, 4))

        # Action buttons
        btn_frame = ctk.CTkFrame(f, fg_color="transparent")
        btn_frame.pack(fill="x", padx=14, pady=8)
        btn_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(btn_frame, text="➕ Add", command=self._add_credential,
                      fg_color=GREEN, hover_color="#008f38", text_color="black",
                      font=("Segoe UI", 12, "bold"), height=36, corner_radius=8
                      ).grid(row=0, column=0, sticky="ew", padx=(0, 3))

        ctk.CTkButton(btn_frame, text="✏ Update", command=self._update_credential,
                      fg_color=ACCENT, hover_color=HIGHLIGHT, text_color=TEXT,
                      font=("Segoe UI", 12, "bold"), height=36, corner_radius=8
                      ).grid(row=0, column=1, sticky="ew", padx=(3, 0))

        sep_frame = ctk.CTkFrame(f, fg_color="transparent")
        sep_frame.pack(fill="x", padx=14, pady=(0, 8))
        sep_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(sep_frame, text="⧉ Copy Password", command=self._copy_password,
                      fg_color="#1e3a5f", hover_color=ACCENT, text_color=TEXT,
                      font=("Segoe UI", 12), height=34, corner_radius=8
                      ).grid(row=0, column=0, sticky="ew", padx=(0, 3))

        ctk.CTkButton(sep_frame, text="👁 View Password", command=self._view_password,
                      fg_color="#1e3a5f", hover_color=ACCENT, text_color=TEXT,
                      font=("Segoe UI", 12), height=34, corner_radius=8
                      ).grid(row=0, column=1, sticky="ew", padx=(3, 0))

        ctk.CTkButton(f, text="🗑 Delete Selected", command=self._delete_credential,
                      fg_color="#3d1111", hover_color="#7a2020", text_color="#ff6b6b",
                      font=("Segoe UI", 12), height=34, corner_radius=8
                      ).pack(fill="x", padx=14, pady=(0, 14))

        self._form_status_var = ctk.StringVar()
        ctk.CTkLabel(f, textvariable=self._form_status_var,
                     font=("Segoe UI", 11), text_color=GREEN,
                     wraplength=280, justify="center").pack(pady=(0, 8))

    # ══════════════════════════════════════════════════════════════════
    # Table helpers
    # ══════════════════════════════════════════════════════════════════

    def _refresh_table(self, query: str = ""):
        for item in self._tree.get_children():
            self._tree.delete(item)

        rows = self.db.search_credentials(query) if query else self.db.get_all_credentials()
        self._all_rows = [dict(r) for r in rows]
        self._count_var.set(f"{len(self._all_rows)} record(s)")

        for i, row in enumerate(self._all_rows):
            tag = "odd" if i % 2 == 0 else "even"
            updated = (row.get("updated_at") or row.get("created_at") or "")[:10]
            self._tree.insert(
                "", "end",
                iid=str(row["id"]),
                values=(row["website"], row["username"], updated),
                tags=(tag,),
            )

    def _on_search(self):
        self._refresh_table(self._search_var.get().strip())
        self._selected_id = None

    def _on_select(self, _event=None):
        sel = self._tree.selection()
        if not sel:
            return
        self._selected_id = int(sel[0])
        row = self.db.get_credential_by_id(self._selected_id)
        if row:
            self._website_var.set(row["website"])
            self._username_var.set(row["username"])
            self._pw_var.set("")          # don't auto-fill decrypted pw
            self._notes_text.delete("1.0", "end")
            self._notes_text.insert("1.0", row["notes"] or "")

    # ══════════════════════════════════════════════════════════════════
    # CRUD
    # ══════════════════════════════════════════════════════════════════

    def _get_form_values(self):
        return (
            self._website_var.get().strip(),
            self._username_var.get().strip(),
            self._pw_var.get(),
            self._notes_text.get("1.0", "end").strip(),
        )

    def _validate_form(self, website, username, password, notes):
        for fn, val in [(validate_website, website),
                        (validate_username, username),
                        (validate_password, password),
                        (validate_notes, notes)]:
            ok, msg = fn(val)
            if not ok:
                self._show_form_error(msg)
                return False
        return True

    def _add_credential(self):
        website, username, password, notes = self._get_form_values()
        if not self._validate_form(website, username, password, notes):
            return
        try:
            enc_pw = self.enc.encrypt(password)
            self.db.add_credential(website, username, enc_pw, notes)
            self._show_form_ok("✓ Credential saved!")
            self._clear_form()
            self._refresh_table(self._search_var.get().strip())
        except Exception as exc:
            logger.error("Add credential error: %s", exc)
            self._show_form_error("Failed to save credential.")

    def _update_credential(self):
        if not self._selected_id:
            self._show_form_error("Select a credential to update.")
            return
        website, username, password, notes = self._get_form_values()

        # If password field empty, keep existing encrypted password
        if not password:
            row = self.db.get_credential_by_id(self._selected_id)
            enc_pw = row["encrypted_password"] if row else ""
        else:
            ok, msg = validate_password(password)
            if not ok:
                self._show_form_error(msg)
                return
            enc_pw = self.enc.encrypt(password)

        ok_w, mw = validate_website(website)
        ok_u, mu = validate_username(username)
        ok_n, mn = validate_notes(notes)
        for ok, m in [(ok_w, mw), (ok_u, mu), (ok_n, mn)]:
            if not ok:
                self._show_form_error(m)
                return
        try:
            self.db.update_credential(self._selected_id, website, username, enc_pw, notes)
            self._show_form_ok("✓ Credential updated!")
            self._refresh_table(self._search_var.get().strip())
        except Exception as exc:
            logger.error("Update error: %s", exc)
            self._show_form_error("Update failed.")

    def _delete_credential(self):
        if not self._selected_id:
            self._show_form_error("Select a credential to delete.")
            return
        row = self.db.get_credential_by_id(self._selected_id)
        label = row["website"] if row else f"ID {self._selected_id}"
        if not messagebox.askyesno("Delete", f"Delete credentials for '{label}'?\n\nThis cannot be undone.", icon="warning"):
            return
        try:
            self.db.delete_credential(self._selected_id)
            self._selected_id = None
            self._clear_form()
            self._refresh_table(self._search_var.get().strip())
            self._show_status("✓ Credential deleted.")
        except Exception as exc:
            logger.error("Delete error: %s", exc)
            self._show_form_error("Delete failed.")

    # ══════════════════════════════════════════════════════════════════
    # Copy / View
    # ══════════════════════════════════════════════════════════════════

    def _copy_password(self):
        if not self._selected_id:
            self._show_form_error("Select a credential first.")
            return
        row = self.db.get_credential_by_id(self._selected_id)
        if not row:
            return
        try:
            pw = self.enc.decrypt(row["encrypted_password"])
            pyperclip.copy(pw)
            self._show_form_ok("✓ Password copied!")
            # Clear clipboard after 30 s
            self.after(30_000, lambda: pyperclip.copy(""))
        except Exception as exc:
            logger.error("Copy error: %s", exc)
            self._show_form_error("Could not decrypt password.")

    def _view_password(self):
        if not self._selected_id:
            self._show_form_error("Select a credential first.")
            return
        row = self.db.get_credential_by_id(self._selected_id)
        if not row:
            return
        try:
            pw = self.enc.decrypt(row["encrypted_password"])
        except Exception:
            self._show_form_error("Decryption failed.")
            return

        # Pop-up that auto-closes after 15 s
        pop = ctk.CTkToplevel(self)
        pop.title("Password")
        pop.geometry("420x200")
        pop.configure(fg_color=BG)
        pop.grab_set()
        pop.resizable(False, False)

        ctk.CTkLabel(pop, text=row["website"],
                     font=("Segoe UI", 14, "bold"), text_color=TEXT).pack(pady=(20, 4))
        pw_frame = ctk.CTkFrame(pop, fg_color=ENTRY_BG, corner_radius=8)
        pw_frame.pack(fill="x", padx=24, pady=6)
        ctk.CTkLabel(pw_frame, text=pw, font=("Courier New", 14),
                     text_color=GREEN, wraplength=340).pack(padx=14, pady=12)

        countdown_var = ctk.StringVar(value="Closes in 15s")
        ctk.CTkLabel(pop, textvariable=countdown_var,
                     font=("Segoe UI", 11), text_color=SUBTEXT).pack()

        def tick(n):
            if not pop.winfo_exists():
                return
            if n <= 0:
                pop.destroy()
                return
            countdown_var.set(f"Closes in {n}s")
            pop.after(1000, tick, n - 1)

        tick(15)

    # ══════════════════════════════════════════════════════════════════
    # Generator
    # ══════════════════════════════════════════════════════════════════

    def _open_generator(self):
        GeneratorWindow(self)

    def _gen_for_form(self):
        """Open generator and pipe the result into the form password field."""
        GeneratorWindow(self, on_use_password=lambda pw: self._pw_var.set(pw))

    def _update_form_strength(self):
        pw = self._pw_var.get()
        if not pw:
            self._form_strength.set(0)
            self._form_strength_label.configure(text="")
            return
        info = self._generator.check_strength(pw)
        self._form_strength.set(info["score"] / 100)
        self._form_strength.configure(progress_color=info["color"])
        self._form_strength_label.configure(text=info["label"], text_color=info["color"])

    def _toggle_pw_visibility(self):
        cur = self._pw_entry.cget("show")
        self._pw_entry.configure(show="" if cur else "●")

    # ══════════════════════════════════════════════════════════════════
    # Backup
    # ══════════════════════════════════════════════════════════════════

    def _export_backup(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON Backup", "*.json"), ("All Files", "*.*")],
            title="Export Backup",
            initialfile="securevault_backup.json",
        )
        if not path:
            return
        try:
            self._backup_mgr.export_backup(self.db, path)
            self._show_status(f"✓ Backup exported to {path}")
        except Exception as exc:
            messagebox.showerror("Export Failed", str(exc))

    def _import_backup(self):
        path = filedialog.askopenfilename(
            filetypes=[("JSON Backup", "*.json"), ("All Files", "*.*")],
            title="Import Backup",
        )
        if not path:
            return
        if not messagebox.askyesno("Import", "Import will merge credentials from the backup.\nProceed?"):
            return
        try:
            count = self._backup_mgr.import_backup(self.db, path)
            self._show_status(f"✓ Imported {count} credential(s).")
            self._refresh_table()
        except Exception as exc:
            messagebox.showerror("Import Failed", str(exc))

    # ══════════════════════════════════════════════════════════════════
    # Helpers
    # ══════════════════════════════════════════════════════════════════

    def _clear_form(self):
        self._website_var.set("")
        self._username_var.set("")
        self._pw_var.set("")
        self._notes_text.delete("1.0", "end")
        self._form_strength.set(0)
        self._form_strength_label.configure(text="")
        self._selected_id = None

    def _show_status(self, msg: str, error: bool = False):
        color = "#ff6b6b" if error else GREEN
        self._status_var.set(msg)
        self.after(4000, lambda: self._status_var.set(""))

    def _show_form_ok(self, msg: str):
        self._form_status_var.set(msg)
        self._form_status_label_color(GREEN)
        self.after(3000, lambda: self._form_status_var.set(""))

    def _show_form_error(self, msg: str):
        self._form_status_var.set(msg)
        self._form_status_label_color("#ff6b6b")
        self.after(4000, lambda: self._form_status_var.set(""))

    def _form_status_label_color(self, color: str):
        # Walk the form frame children to find the status label
        for w in self._form_frame.winfo_children():
            if isinstance(w, ctk.CTkLabel) and w.cget("textvariable") == str(self._form_status_var):
                w.configure(text_color=color)
                return

    def _logout(self):
        self.enc.clear()
        self.on_logout()
