"""
Password Generator pop-up window with strength indicator.
"""

import customtkinter as ctk
from tkinter import messagebox
import pyperclip
import logging

from security.password_generator import PasswordGenerator, GeneratorOptions

logger = logging.getLogger(__name__)

BG        = "#1a1a2e"
PANEL     = "#16213e"
ACCENT    = "#0f3460"
HIGHLIGHT = "#e94560"
TEXT      = "#eaeaea"
SUBTEXT   = "#a0a0b0"
ENTRY_BG  = "#0d2137"
BTN_HOVER = "#c73652"
GREEN     = "#00C851"


class GeneratorWindow(ctk.CTkToplevel):
    """Standalone password generator window."""

    def __init__(self, master, on_use_password=None):
        super().__init__(master)
        self.title("Password Generator")
        self.geometry("480x600")
        self.resizable(False, False)
        self.configure(fg_color=BG)
        self.grab_set()  # modal

        self._generator     = PasswordGenerator()
        self._on_use_pw     = on_use_password
        self._generated_pw  = ""
        self._build_ui()
        self._generate()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self):
        pad = {"padx": 24, "pady": 6}

        ctk.CTkLabel(self, text="🔑 Password Generator",
                     font=("Segoe UI", 18, "bold"), text_color=TEXT).pack(pady=(20, 4))
        ctk.CTkLabel(self, text="Cryptographically secure via secrets module",
                     font=("Segoe UI", 11), text_color=SUBTEXT).pack(pady=(0, 12))

        # ── Generated password display ─────────────────────────────────
        pw_frame = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=10)
        pw_frame.pack(fill="x", **pad)

        self._pw_var = ctk.StringVar()
        self._pw_display = ctk.CTkEntry(
            pw_frame, textvariable=self._pw_var, state="readonly",
            font=("Courier New", 13), text_color=GREEN,
            fg_color=ENTRY_BG, border_color=ACCENT, height=44,
        )
        self._pw_display.pack(fill="x", padx=8, pady=8)

        # ── Strength bar ───────────────────────────────────────────────
        strength_frame = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=10)
        strength_frame.pack(fill="x", **pad)
        strength_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(strength_frame, text="Strength:",
                     font=("Segoe UI", 12), text_color=SUBTEXT).grid(
            row=0, column=0, padx=(10, 6), pady=8, sticky="w")

        self._strength_bar = ctk.CTkProgressBar(
            strength_frame, width=200, height=14, corner_radius=7,
            fg_color=ACCENT, progress_color=HIGHLIGHT,
        )
        self._strength_bar.grid(row=0, column=1, padx=4, pady=8, sticky="ew")
        self._strength_bar.set(0)

        self._strength_label = ctk.CTkLabel(
            strength_frame, text="", font=("Segoe UI", 12, "bold"), text_color=HIGHLIGHT)
        self._strength_label.grid(row=0, column=2, padx=(6, 10), pady=8)

        # ── Length slider ──────────────────────────────────────────────
        len_frame = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=10)
        len_frame.pack(fill="x", **pad)

        header = ctk.CTkFrame(len_frame, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(10, 0))
        ctk.CTkLabel(header, text="Length:", font=("Segoe UI", 12), text_color=SUBTEXT).pack(side="left")
        self._len_label = ctk.CTkLabel(header, text="16",
                                       font=("Segoe UI", 12, "bold"), text_color=TEXT)
        self._len_label.pack(side="right")

        self._length_var = ctk.IntVar(value=16)
        ctk.CTkSlider(
            len_frame, from_=6, to=64,
            variable=self._length_var, command=self._on_length_change,
            button_color=HIGHLIGHT, button_hover_color=BTN_HOVER,
            progress_color=ACCENT,
        ).pack(fill="x", padx=10, pady=(4, 10))

        # ── Character toggles ──────────────────────────────────────────
        opts_frame = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=10)
        opts_frame.pack(fill="x", **pad)
        ctk.CTkLabel(opts_frame, text="Include:", font=("Segoe UI", 12, "bold"),
                     text_color=TEXT).pack(anchor="w", padx=12, pady=(10, 4))

        self._upper_var   = ctk.BooleanVar(value=True)
        self._lower_var   = ctk.BooleanVar(value=True)
        self._digits_var  = ctk.BooleanVar(value=True)
        self._special_var = ctk.BooleanVar(value=True)

        toggles = [
            ("Uppercase (A–Z)",     self._upper_var),
            ("Lowercase (a–z)",     self._lower_var),
            ("Numbers (0–9)",       self._digits_var),
            ("Special (!@#$…)",     self._special_var),
        ]
        for label, var in toggles:
            ctk.CTkCheckBox(
                opts_frame, text=label, variable=var,
                command=self._generate,
                fg_color=HIGHLIGHT, hover_color=BTN_HOVER,
                text_color=TEXT, font=("Segoe UI", 12),
            ).pack(anchor="w", padx=20, pady=3)
        ctk.CTkFrame(opts_frame, fg_color="transparent", height=8).pack()

        # ── Buttons ────────────────────────────────────────────────────
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=24, pady=10)
        btn_frame.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkButton(btn_frame, text="↻ Regenerate", command=self._generate,
                      fg_color=ACCENT, hover_color=HIGHLIGHT,
                      font=("Segoe UI", 12, "bold"), height=38, corner_radius=8
                      ).grid(row=0, column=0, padx=4, sticky="ew")

        ctk.CTkButton(btn_frame, text="⧉ Copy", command=self._copy,
                      fg_color=ACCENT, hover_color=HIGHLIGHT,
                      font=("Segoe UI", 12, "bold"), height=38, corner_radius=8
                      ).grid(row=0, column=1, padx=4, sticky="ew")

        if self._on_use_pw:
            ctk.CTkButton(btn_frame, text="✔ Use", command=self._use,
                          fg_color=HIGHLIGHT, hover_color=BTN_HOVER,
                          font=("Segoe UI", 12, "bold"), height=38, corner_radius=8
                          ).grid(row=0, column=2, padx=4, sticky="ew")

        self._status_var = ctk.StringVar()
        ctk.CTkLabel(self, textvariable=self._status_var,
                     font=("Segoe UI", 11), text_color=GREEN).pack(pady=4)

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _on_length_change(self, value):
        self._len_label.configure(text=str(int(value)))
        self._generate()

    def _generate(self, *_):
        opts = GeneratorOptions(
            length=int(self._length_var.get()),
            uppercase=self._upper_var.get(),
            lowercase=self._lower_var.get(),
            digits=self._digits_var.get(),
            special=self._special_var.get(),
        )
        try:
            pw = self._generator.generate(opts)
            self._generated_pw = pw
            self._pw_var.set(pw)
            self._update_strength(pw)
            self._status_var.set("")
        except ValueError as exc:
            self._status_var.set(str(exc))

    def _update_strength(self, pw: str):
        info = self._generator.check_strength(pw)
        self._strength_bar.set(info["score"] / 100)
        self._strength_bar.configure(progress_color=info["color"])
        self._strength_label.configure(text=info["label"], text_color=info["color"])

    def _copy(self):
        if self._generated_pw:
            try:
                pyperclip.copy(self._generated_pw)
                self._status_var.set("✓ Copied to clipboard!")
                self.after(3000, lambda: self._status_var.set(""))
            except Exception:
                self._status_var.set("Clipboard not available.")

    def _use(self):
        if self._generated_pw and self._on_use_pw:
            self._on_use_pw(self._generated_pw)
            self.destroy()
