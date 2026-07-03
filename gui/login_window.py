"""
Login / Setup window for the Password Manager.
Handles both first-time master password creation and subsequent logins.
"""

import customtkinter as ctk
from tkinter import messagebox
import logging

from security.authentication import hash_master_password, verify_master_password
from security.encryption import EncryptionManager
from utils.validators import validate_master_password

logger = logging.getLogger(__name__)

# ── Colour palette ────────────────────────────────────────────────────────────
BG        = "#1a1a2e"
PANEL     = "#16213e"
ACCENT    = "#0f3460"
HIGHLIGHT = "#e94560"
TEXT      = "#eaeaea"
SUBTEXT   = "#a0a0b0"
ENTRY_BG  = "#0d2137"
BTN_HOVER = "#c73652"


class LoginWindow(ctk.CTkFrame):
    """
    Embedded frame rendered inside the root window.
    Calls `on_login_success(encryption_manager)` when authentication passes.
    """

    def __init__(self, master, db_manager, on_login_success):
        super().__init__(master, fg_color=BG)
        self.db_manager       = db_manager
        self.on_login_success = on_login_success
        self._is_setup_mode   = not db_manager.has_master_password()
        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        self.pack(fill="both", expand=True)

        # ── Outer centring wrapper ─────────────────────────────────────
        outer = ctk.CTkFrame(self, fg_color=BG)
        outer.pack(fill="both", expand=True)
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_columnconfigure(0, weight=1)

        card = ctk.CTkFrame(outer, fg_color=PANEL, corner_radius=16,
                            border_width=1, border_color=ACCENT)
        card.grid(row=0, column=0, padx=40, pady=40, ipadx=20, ipady=20)

        # ── Logo / icon ────────────────────────────────────────────────
        ctk.CTkLabel(card, text="🔐", font=("Segoe UI Emoji", 52)).pack(pady=(30, 4))
        ctk.CTkLabel(card, text="SecureVault",
                     font=("Segoe UI", 26, "bold"), text_color=TEXT).pack()
        ctk.CTkLabel(card, text="Password Manager",
                     font=("Segoe UI", 13), text_color=SUBTEXT).pack(pady=(0, 20))

        mode_label = "Create Master Password" if self._is_setup_mode else "Enter Master Password"
        ctk.CTkLabel(card, text=mode_label,
                     font=("Segoe UI", 14, "bold"), text_color=HIGHLIGHT).pack(pady=(0, 12))

        # ── Password entry ─────────────────────────────────────────────
        self._pw_var = ctk.StringVar()
        self._pw_entry = ctk.CTkEntry(
            card, textvariable=self._pw_var, show="●",
            placeholder_text="Master password…",
            width=300, height=44, corner_radius=10,
            fg_color=ENTRY_BG, border_color=ACCENT, text_color=TEXT,
            font=("Segoe UI", 13),
        )
        self._pw_entry.pack(pady=6)
        self._pw_entry.bind("<Return>", lambda _e: self._submit())

        # ── Confirm entry (setup mode only) ───────────────────────────
        if self._is_setup_mode:
            self._confirm_var = ctk.StringVar()
            self._confirm_entry = ctk.CTkEntry(
                card, textvariable=self._confirm_var, show="●",
                placeholder_text="Confirm master password…",
                width=300, height=44, corner_radius=10,
                fg_color=ENTRY_BG, border_color=ACCENT, text_color=TEXT,
                font=("Segoe UI", 13),
            )
            self._confirm_entry.pack(pady=6)
            self._confirm_entry.bind("<Return>", lambda _e: self._submit())

        # ── Show / hide toggle ─────────────────────────────────────────
        self._show_pw = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            card, text="Show password", variable=self._show_pw,
            command=self._toggle_show,
            fg_color=HIGHLIGHT, hover_color=BTN_HOVER,
            text_color=SUBTEXT, font=("Segoe UI", 12),
        ).pack(pady=(4, 12))

        # ── Submit button ──────────────────────────────────────────────
        btn_text = "Create Vault" if self._is_setup_mode else "Unlock Vault"
        ctk.CTkButton(
            card, text=btn_text, command=self._submit,
            width=300, height=44, corner_radius=10,
            fg_color=HIGHLIGHT, hover_color=BTN_HOVER,
            font=("Segoe UI", 14, "bold"), text_color="white",
        ).pack(pady=6)

        # ── Status label ───────────────────────────────────────────────
        self._status_var = ctk.StringVar()
        ctk.CTkLabel(card, textvariable=self._status_var,
                     font=("Segoe UI", 12), text_color="#ff6b6b").pack(pady=(8, 20))

        # ── Info note ─────────────────────────────────────────────────
        note = ("⚠  Your master password cannot be recovered.\n"
                "Store it somewhere safe!") if self._is_setup_mode else \
               "All data is encrypted with your master password."
        ctk.CTkLabel(card, text=note, font=("Segoe UI", 11),
                     text_color=SUBTEXT, wraplength=280, justify="center").pack(pady=(0, 20))

        self._pw_entry.focus_set()

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _toggle_show(self):
        char = "" if self._show_pw.get() else "●"
        self._pw_entry.configure(show=char)
        if self._is_setup_mode:
            self._confirm_entry.configure(show=char)

    def _submit(self):
        password = self._pw_var.get()

        valid, msg = validate_master_password(password)
        if not valid:
            self._status_var.set(msg)
            return

        if self._is_setup_mode:
            self._create_vault(password)
        else:
            self._login(password)

    def _create_vault(self, password: str):
        confirm = self._confirm_var.get()
        if password != confirm:
            self._status_var.set("Passwords do not match.")
            return

        try:
            master_hash  = hash_master_password(password)
            enc_manager  = EncryptionManager()
            salt_bytes   = enc_manager.initialize(password)
            salt_hex     = salt_bytes.hex()

            self.db_manager.save_master_password(master_hash, salt_hex)

            self._status_var.set("Vault created! Logging in…")
            self.after(500, lambda: self.on_login_success(enc_manager))
        except Exception as exc:
            logger.error("Vault creation error: %s", exc)
            self._status_var.set("Error creating vault. Please try again.")

    def _login(self, password: str):
        try:
            stored_hash = self.db_manager.get_master_hash()
            if not stored_hash or not verify_master_password(password, stored_hash):
                self._status_var.set("Incorrect master password.")
                self._pw_var.set("")
                return

            salt_bytes  = self.db_manager.get_encryption_salt()
            enc_manager = EncryptionManager()
            enc_manager.initialize(password, salt_bytes)

            self._status_var.set("Unlocking vault…")
            self.after(300, lambda: self.on_login_success(enc_manager))
        except Exception as exc:
            logger.error("Login error: %s", exc)
            self._status_var.set("Login failed. Please try again.")
