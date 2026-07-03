"""
SecureVault — Password Manager
Entry point: initialises the application, manages screen transitions.
"""

import sys
import logging
from pathlib import Path

# Make the package importable when running as `python main.py`
sys.path.insert(0, str(Path(__file__).parent))

import customtkinter as ctk

from database.database_manager import DatabaseManager
from gui.login_window import LoginWindow
from gui.dashboard import Dashboard

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("main")

# ── CustomTkinter global settings ─────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    """Root application window — manages screen transitions."""

    MIN_W, MIN_H = 1024, 680
    TITLE        = "SecureVault — Password Manager"

    def __init__(self):
        super().__init__()
        self.title(self.TITLE)
        self.geometry(f"{self.MIN_W}x{self.MIN_H}")
        self.minsize(self.MIN_W, self.MIN_H)
        self.configure(fg_color="#1a1a2e")

        # Centre window on screen
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = (sw - self.MIN_W) // 2
        y = (sh - self.MIN_H) // 2
        self.geometry(f"{self.MIN_W}x{self.MIN_H}+{x}+{y}")

        self._db = DatabaseManager()
        self._current_screen = None
        self._show_login()

    # ------------------------------------------------------------------
    # Screen transitions
    # ------------------------------------------------------------------

    def _clear_screen(self):
        if self._current_screen and self._current_screen.winfo_exists():
            self._current_screen.destroy()
        self._current_screen = None

    def _show_login(self):
        self._clear_screen()
        self._current_screen = LoginWindow(
            master=self,
            db_manager=self._db,
            on_login_success=self._show_dashboard,
        )

    def _show_dashboard(self, enc_manager):
        self._clear_screen()
        self._current_screen = Dashboard(
            master=self,
            db_manager=self._db,
            enc_manager=enc_manager,
            on_logout=self._show_login,
        )


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
