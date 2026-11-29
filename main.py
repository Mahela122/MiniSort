"""Entry point for MiniSort — Smart Spreadsheet Organizer for Windows."""

from __future__ import annotations

import ctypes
import sys

from utils.logger import get_logger, setup_logger


def _enable_windows_dpi_awareness() -> None:
    """Ensure sharp rendering on Windows high-DPI displays."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def main() -> None:
    setup_logger()
    logger = get_logger("app")
    _enable_windows_dpi_awareness()

    try:
        from ui.main_window import MainWindow

        initial_file = sys.argv[1].strip() if len(sys.argv) > 1 and sys.argv[1].strip() else None
        app = MainWindow(
            show_splash=True,
            show_welcome=True,
            splash_duration_sec=3.0,
            initial_file=initial_file,
        )

        app.mainloop()
    except Exception:
        logger.exception("Fatal startup error in MiniSort")
        try:
            import tkinter as tk
            from tkinter import messagebox

            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "MiniSort",
                "MiniSort encountered an unexpected problem while starting.\n"
                "Please restart the application. Technical details were written to the local log.",
            )
            root.destroy()
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
