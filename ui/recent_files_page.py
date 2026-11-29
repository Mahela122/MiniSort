"""Recent Files Page allowing users to reopen, remove, or clear local file history."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import customtkinter as ctk

from ui.components import (
    Card,
    EmptyState,
    PrimaryButton,
    SecondaryButton,
    SectionHeader,
    show_confirm_dialog,
)
from utils.helpers import truncate_text

if TYPE_CHECKING:
    from ui.main_window import MainWindow


class RecentFilesPage(ctk.CTkScrollableFrame):
    """Displays recently opened spreadsheets stored locally in MiniSort's JSON settings."""

    def __init__(self, master: ctk.CTkBaseClass, app: MainWindow) -> None:
        super().__init__(master, fg_color=app.theme.color("bg_app"), corner_radius=0)
        self._app = app
        self._theme = app.theme
        self.refresh()

    def refresh(self) -> None:
        for child in self.winfo_children():
            child.destroy()

        pad_x = 28
        recent = self._app.config.get_recent_files()

        header = SectionHeader(
            self,
            self._theme,
            title="Recent Files",
            subtitle="Quickly reopen spreadsheets you worked on recently, or manage your local file history.",
        )
        header.pack(fill="x", padx=pad_x, pady=(20, 14))

        if recent:
            SecondaryButton(
                header.actions_frame,
                self._theme,
                text="Clear Recent History",
                icon_name="trash",
                command=self._clear_all,
                height=34,
            ).pack(side="right")

        if not recent:
            wrap = ctk.CTkFrame(self, fg_color="transparent", height=480)
            wrap.pack(fill="both", expand=True, padx=pad_x, pady=10)
            wrap.pack_propagate(False)
            EmptyState(
                wrap,
                self._theme,
                title="No recent files yet",
                description="Spreadsheets you import will appear here so you can reopen them in one click.",
                button_text="Import Spreadsheet",
                on_action=self._app.prompt_import_file,
                icon_name="recent",
            ).pack(fill="both", expand=True)
            return

        list_card = Card(self, self._theme, subtle=False, corner_radius=10)
        list_card.pack(fill="x", padx=pad_x, pady=(0, 24))

        # Column header row (shared uniform weights for exact alignment)
        rec_weights = (3, 4, 1, 2, 2)
        tbl_hdr = ctk.CTkFrame(list_card, fg_color=self._theme.color("bg_subtle"), corner_radius=6)
        tbl_hdr.pack(fill="x", padx=14, pady=(14, 6))
        for i, (w, lbl) in enumerate(zip(rec_weights, ("File Name", "File Location", "Type", "Last Opened", "Actions"))):
            tbl_hdr.grid_columnconfigure(i, weight=w, uniform="recent_cols")
            ctk.CTkLabel(
                tbl_hdr,
                text=lbl,
                width=10,
                font=self._theme.font(12, "bold"),
                text_color=self._theme.color("text_primary"),
                anchor="w",
            ).grid(row=0, column=i, sticky="ew", padx=10, pady=8)

        for idx, entry in enumerate(recent):
            path_str = entry.get("path", "")
            exists = Path(path_str).exists()

            row = ctk.CTkFrame(
                list_card,
                fg_color=self._theme.color("bg_subtle") if idx % 2 == 1 else "transparent",
                corner_radius=6,
            )
            row.pack(fill="x", padx=14, pady=2)
            for i, w in enumerate(rec_weights):
                row.grid_columnconfigure(i, weight=w, uniform="recent_cols")

            name_text = entry.get("name", "Unknown")
            if not exists:
                name_text += "  (Missing)"

            ctk.CTkLabel(
                row,
                text=truncate_text(name_text, 34),
                width=10,
                font=self._theme.font(12, "bold"),
                text_color=self._theme.color("text_primary") if exists else self._theme.color("text_muted"),
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=10, pady=10)

            ctk.CTkLabel(
                row,
                text=truncate_text(path_str, 52),
                width=10,
                font=self._theme.font(11, "normal"),
                text_color=self._theme.color("text_secondary"),
                anchor="w",
            ).grid(row=0, column=1, sticky="ew", padx=10, pady=10)

            ctk.CTkLabel(
                row,
                text=entry.get("file_type", "—"),
                width=10,
                font=self._theme.font(11, "bold"),
                text_color=self._theme.color("text_primary"),
                anchor="w",
            ).grid(row=0, column=2, sticky="ew", padx=10, pady=10)

            ctk.CTkLabel(
                row,
                text=entry.get("last_opened", "—"),
                width=10,
                font=self._theme.font(11, "normal"),
                text_color=self._theme.color("text_muted"),
                anchor="w",
            ).grid(row=0, column=3, sticky="ew", padx=10, pady=10)

            act = ctk.CTkFrame(row, fg_color="transparent")
            act.grid(row=0, column=4, sticky="e", padx=8, pady=6)

            PrimaryButton(
                act,
                self._theme,
                text="Open",
                command=lambda p=path_str: self._reopen(p),
                width=72,
                height=30,
            ).pack(side="left", padx=(0, 6))

            SecondaryButton(
                act,
                self._theme,
                text="Remove",
                command=lambda p=path_str: self._remove_one(p),
                width=74,
                height=30,
            ).pack(side="left")

        ctk.CTkFrame(list_card, height=12, fg_color="transparent").pack()

    def _reopen(self, path_str: str) -> None:
        if not Path(path_str).exists():
            remove_it = show_confirm_dialog(
                self._app,
                self._theme,
                title="File No Longer Exists",
                message=(
                    f"The file could not be found at:\n{path_str}\n\n"
                    "It may have been moved, renamed, or deleted. Would you like to remove it from Recent Files?"
                ),
                confirm_text="Remove Entry",
                cancel_text="Keep Entry",
            )
            if remove_it:
                self._app.config.remove_recent_file(path_str)
                self.refresh()
                self._app.refresh_dashboard()
            return

        self._app.import_file_from_path(path_str)

    def _remove_one(self, path_str: str) -> None:
        self._app.config.remove_recent_file(path_str)
        self.refresh()
        self._app.refresh_dashboard()

    def _clear_all(self) -> None:
        if not show_confirm_dialog(
            self._app,
            self._theme,
            title="Clear Recent Files History?",
            message="Remove all entries from your Recent Files list? This does not delete any actual spreadsheet files on your computer.",
            confirm_text="Clear History",
        ):
            return
        self._app.config.clear_recent_files()
        self.refresh()
        self._app.refresh_dashboard()
