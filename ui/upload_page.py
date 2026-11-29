"""Reusable upload / drag-and-drop widget and file selection helper for MiniSort."""

from __future__ import annotations

import os
from tkinter import filedialog
from typing import Any, Callable

import customtkinter as ctk

from ui.components import Card, PrimaryButton
from ui.theme import ThemeManager


def parse_dropped_file_path(raw_data: str) -> str | None:
    """Extract the first file path from a TkinterDnD drop event payload."""
    if not raw_data:
        return None
    text = raw_data.strip()
    # Windows paths with spaces are wrapped in curly braces: {C:\path with spaces\file.csv}
    if text.startswith("{"):
        end = text.find("}")
        if end != -1:
            return text[1:end]
    parts = text.split()
    return parts[0] if parts else None


def prompt_open_spreadsheet(initial_dir: str | None = None) -> str | None:
    """Open the native Windows file picker for CSV and Excel files."""
    start_dir = initial_dir if (initial_dir and os.path.isdir(initial_dir)) else os.path.expanduser("~")
    path = filedialog.askopenfilename(
        title="Import Spreadsheet File — MiniSort",
        initialdir=start_dir,
        filetypes=[
            ("Spreadsheet Files", "*.csv *.xlsx *.xls"),
            ("Excel Files", "*.xlsx *.xls"),
            ("CSV Files", "*.csv"),
            ("All Files", "*.*"),
        ],
    )
    return path or None


class UploadDropZone(Card):
    """Minimalist black-and-white file upload drop area supporting browse and drag-and-drop."""

    def __init__(
        self,
        master: Any,
        theme: ThemeManager,
        on_browse: Callable[[], None],
        on_file_dropped: Callable[[str], None] | None = None,
        compact: bool = False,
    ) -> None:
        super().__init__(master, theme, subtle=True, corner_radius=12)
        self._theme = theme
        self._on_browse = on_browse
        self._on_file_dropped = on_file_dropped

        pad_y = 18 if compact else 28
        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=24, pady=pad_y)

        icon_badge = ctk.CTkFrame(
            inner,
            width=48,
            height=48,
            corner_radius=24,
            fg_color=theme.color("bg_surface"),
            border_width=1,
            border_color=theme.color("border"),
        )
        icon_badge.pack(pady=(0, 10))
        icon_badge.pack_propagate(False)
        ctk.CTkLabel(
            icon_badge,
            text="",
            image=theme.icon("upload", "dark", 22),
        ).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            inner,
            text="Drop your CSV or Excel file here",
            font=theme.font(15, "bold"),
            text_color=theme.color("text_primary"),
        ).pack(pady=(0, 4))

        ctk.CTkLabel(
            inner,
            text="Supports .csv, .xlsx and .xls files  •  Processed 100% locally on your computer",
            font=theme.font(12, "normal"),
            text_color=theme.color("text_secondary"),
        ).pack(pady=(0, 14))

        PrimaryButton(
            inner,
            theme,
            text="Browse & Import File",
            icon_name="folder",
            command=on_browse,
            width=210,
            height=40,
        ).pack()

        # Enable drag-and-drop on this dropzone when tkinterdnd2 is active
        self._register_dnd()

    def _register_dnd(self) -> None:
        if self._on_file_dropped is None:
            return
        try:
            from tkinterdnd2 import DND_FILES

            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._handle_drop)
            self.dnd_bind("<<DropEnter>>", self._handle_drag_enter)
            self.dnd_bind("<<DropLeave>>", self._handle_drag_leave)
        except Exception:
            # Drag-and-drop gracefully degrades if unavailable; browse button always works.
            pass

    def _handle_drag_enter(self, event: Any) -> Any:
        self.configure(border_color=self._theme.color("border_dark"), border_width=2)
        return getattr(event, "action", None)

    def _handle_drag_leave(self, _event: Any) -> None:
        self.configure(border_color=self._theme.color("border"), border_width=1)

    def _handle_drop(self, event: Any) -> None:
        self.configure(border_color=self._theme.color("border"), border_width=1)
        path = parse_dropped_file_path(getattr(event, "data", ""))
        if path and self._on_file_dropped:
            self._on_file_dropped(path)
