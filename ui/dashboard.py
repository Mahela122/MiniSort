"""Dashboard view for MiniSort — welcoming overview, quick actions, and dataset summary."""

from __future__ import annotations

from typing import TYPE_CHECKING

import customtkinter as ctk

from ui.components import (
    Card,
    DataTable,
    GhostButton,
    PrimaryButton,
    SecondaryButton,
    SectionHeader,
    StatTile,
)
from ui.upload_page import UploadDropZone
from utils.helpers import format_int, truncate_text

if TYPE_CHECKING:
    from ui.main_window import MainWindow


class DashboardPage(ctk.CTkScrollableFrame):
    """Welcoming Dashboard with empty state, quick actions, session info, and active dataset summary."""

    def __init__(self, master: ctk.CTkBaseClass, app: MainWindow) -> None:
        super().__init__(
            master,
            fg_color=app.theme.color("bg_app"),
            corner_radius=0,
        )
        self._app = app
        self._theme = app.theme
        self._preview_table: DataTable | None = None
        self.refresh()

    def refresh(self) -> None:
        for child in self.winfo_children():
            child.destroy()

        pad_x = 28
        # Welcome header
        header = SectionHeader(
            self,
            self._theme,
            title="Organize your data easily.",
            subtitle="Import, sort, clean and manage your spreadsheet files in a few simple steps.",
            title_size=26,
        )
        header.pack(fill="x", padx=pad_x, pady=(24, 18))

        # Main action cards row
        actions_row = ctk.CTkFrame(self, fg_color="transparent")
        actions_row.pack(fill="x", padx=pad_x, pady=(0, 18))
        for col_idx in range(4):
            actions_row.grid_columnconfigure(col_idx, weight=1, uniform="actions")

        has_data = self._app.has_dataset()
        action_specs = [
            (
                "Import File",
                "Open a CSV or Excel spreadsheet",
                "upload",
                True,
                self._app.prompt_import_file,
            ),
            (
                "Sort Dataset",
                "Organize rows by one or more columns",
                "sort",
                False,
                lambda: self._app.navigate("sort"),
            ),
            (
                "Clean Dataset",
                "Fix duplicates, blanks and spacing",
                "clean",
                False,
                lambda: self._app.navigate("clean"),
            ),
            (
                "View Recent Files",
                "Reopen spreadsheets you used before",
                "recent",
                False,
                lambda: self._app.navigate("recent"),
            ),
        ]

        for idx, (title, desc, icon_name, is_primary, cmd) in enumerate(action_specs):
            card = Card(self._theme_parent(actions_row), self._theme, subtle=False, corner_radius=10)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 8, 0))

            ctk.CTkLabel(
                card,
                text="",
                image=self._theme.icon(icon_name, "dark", 20),
                anchor="w",
            ).pack(anchor="w", padx=16, pady=(14, 8))

            ctk.CTkLabel(
                card,
                text=title,
                font=self._theme.font(14, "bold"),
                text_color=self._theme.color("text_primary"),
                anchor="w",
            ).pack(anchor="w", padx=16)

            ctk.CTkLabel(
                card,
                text=desc,
                font=self._theme.font(12, "normal"),
                text_color=self._theme.color("text_secondary"),
                anchor="w",
                wraplength=190,
                justify="left",
            ).pack(anchor="w", padx=16, pady=(2, 12))

            btn_cls = PrimaryButton if is_primary else SecondaryButton
            btn_label = "Open File" if is_primary else "Open"
            btn = btn_cls(card, self._theme, text=btn_label, command=cmd, height=34)
            btn.pack(fill="x", padx=16, pady=(0, 14))

        # Session overview strip
        session_row = ctk.CTkFrame(self, fg_color="transparent")
        session_row.pack(fill="x", padx=pad_x, pady=(0, 18))
        for i in range(3):
            session_row.grid_columnconfigure(i, weight=1, uniform="session")

        last_file = self._app.last_processed_file or "None yet"
        StatTile(
            session_row,
            self._theme,
            label="Last Processed File",
            value=truncate_text(last_file, 26),
            subtle=True,
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        StatTile(
            session_row,
            self._theme,
            label="Files Processed This Session",
            value=format_int(self._app.files_processed_count),
            subtle=True,
        ).grid(row=0, column=1, sticky="nsew", padx=4)

        recent_count = len(self._app.config.get_recent_files())
        StatTile(
            session_row,
            self._theme,
            label="Saved Recent Files",
            value=format_int(recent_count),
            subtle=True,
        ).grid(row=0, column=2, sticky="nsew", padx=(8, 0))

        # Main workspace area: either Active Dataset Summary + Preview OR Welcoming Empty State
        if has_data and self._app.dataset_summary is not None:
            self._render_active_dataset(pad_x)
        else:
            self._render_empty_getting_started(pad_x)

        # Recently opened files quick section
        self._render_recent_files_strip(pad_x)

    @staticmethod
    def _theme_parent(widget: ctk.CTkBaseClass) -> ctk.CTkBaseClass:
        return widget

    def _render_empty_getting_started(self, pad_x: int) -> None:
        dropzone = UploadDropZone(
            self,
            self._theme,
            on_browse=self._app.prompt_import_file,
            on_file_dropped=self._app.import_file_from_path,
        )
        dropzone.pack(fill="x", padx=pad_x, pady=(0, 18))

        # 3-step beginner guide card
        guide = Card(self, self._theme, subtle=False, corner_radius=10)
        guide.pack(fill="x", padx=pad_x, pady=(0, 18))

        ctk.CTkLabel(
            guide,
            text="How to get started in 3 simple steps",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=18, pady=(14, 10))

        steps_frame = ctk.CTkFrame(guide, fg_color="transparent")
        steps_frame.pack(fill="x", padx=18, pady=(0, 16))
        for i in range(3):
            steps_frame.grid_columnconfigure(i, weight=1, uniform="steps")

        steps = [
            ("1", "Import your file", "Choose any CSV or Excel (.xlsx, .xls) file from your computer."),
            ("2", "Sort, filter, or clean", "Pick a column to sort, narrow down records, or remove duplicates."),
            ("3", "Preview & export", "Check the before-and-after preview and save a brand-new file safely."),
        ]
        for idx, (num, title, desc) in enumerate(steps):
            box = Card(steps_frame, self._theme, subtle=True, corner_radius=8)
            box.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 8, 0))

            badge = ctk.CTkLabel(
                box,
                text=num,
                width=26,
                height=26,
                corner_radius=13,
                fg_color=self._theme.color("btn_primary_bg"),
                text_color=self._theme.color("btn_primary_text"),
                font=self._theme.font(12, "bold"),
            )
            badge.pack(anchor="w", padx=14, pady=(12, 6))

            ctk.CTkLabel(
                box,
                text=title,
                font=self._theme.font(13, "bold"),
                text_color=self._theme.color("text_primary"),
            ).pack(anchor="w", padx=14)

            ctk.CTkLabel(
                box,
                text=desc,
                font=self._theme.font(12, "normal"),
                text_color=self._theme.color("text_secondary"),
                wraplength=240,
                justify="left",
            ).pack(anchor="w", padx=14, pady=(2, 12))

    def _render_active_dataset(self, pad_x: int) -> None:
        summary = self._app.dataset_summary
        assert summary is not None

        card = Card(self, self._theme, subtle=False, corner_radius=10)
        card.pack(fill="x", padx=pad_x, pady=(0, 16))

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 10))

        file_line = f"File: {summary.file_name}"
        if summary.sheet_name:
            file_line += f"  (Sheet: {summary.sheet_name})"
        ctk.CTkLabel(
            top,
            text=file_line,
            font=self._theme.font(16, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(side="left")

        btn_bar = ctk.CTkFrame(top, fg_color="transparent")
        btn_bar.pack(side="right")

        SecondaryButton(
            btn_bar,
            self._theme,
            text="Inspect Column Types",
            icon_name="table",
            command=self._app.open_preview_page,
            height=34,
        ).pack(side="left", padx=(0, 8))

        PrimaryButton(
            btn_bar,
            self._theme,
            text="Sort This Dataset",
            icon_name="sort",
            command=lambda: self._app.navigate("sort"),
            height=34,
        ).pack(side="left")

        # Dataset summary metrics grid
        metrics = ctk.CTkFrame(card, fg_color="transparent")
        metrics.pack(fill="x", padx=18, pady=(0, 14))
        for i in range(6):
            metrics.grid_columnconfigure(i, weight=1, uniform="dsum")

        items = [
            ("Total Records", format_int(summary.total_rows)),
            ("Total Columns", format_int(summary.total_columns)),
            ("Numeric Columns", format_int(summary.numeric_columns)),
            ("Text Columns", format_int(summary.text_columns)),
            ("Date Columns", format_int(summary.date_columns)),
            ("Missing Values", format_int(summary.missing_values)),
        ]
        for idx, (lbl, val) in enumerate(items):
            tile = Card(metrics, self._theme, subtle=True, corner_radius=8)
            tile.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 6, 0))
            ctk.CTkLabel(
                tile,
                text=lbl,
                font=self._theme.font(11, "normal"),
                text_color=self._theme.color("text_muted"),
            ).pack(anchor="w", padx=10, pady=(8, 1))
            ctk.CTkLabel(
                tile,
                text=val,
                font=self._theme.font(17, "bold"),
                text_color=self._theme.color("text_primary"),
            ).pack(anchor="w", padx=10, pady=(0, 8))

        # Additional notices (e.g. duplicates, renamed headers)
        extra_notes: list[str] = []
        if summary.duplicate_rows > 0:
            extra_notes.append(f"{format_int(summary.duplicate_rows)} duplicate rows detected")
        if summary.empty_columns > 0:
            extra_notes.append(f"{format_int(summary.empty_columns)} empty columns detected")
        extra_notes.extend(summary.import_notices)

        if extra_notes:
            note_strip = Card(card, self._theme, subtle=True, corner_radius=6)
            note_strip.pack(fill="x", padx=18, pady=(0, 14))
            ctk.CTkLabel(
                note_strip,
                text="Notes: " + "  •  ".join(extra_notes),
                font=self._theme.font(12, "normal"),
                text_color=self._theme.color("text_secondary"),
                anchor="w",
                wraplength=860,
                justify="left",
            ).pack(anchor="w", padx=12, pady=8)

        # Embedded quick preview table
        preview_wrap = ctk.CTkFrame(self, fg_color="transparent", height=320)
        preview_wrap.pack(fill="x", padx=pad_x, pady=(0, 18))
        preview_wrap.pack_propagate(False)

        self._preview_table = DataTable(
            preview_wrap,
            self._theme,
            page_size=self._app.get_preview_page_size(),
            title="Current Dataset Preview",
        )
        self._preview_table.pack(fill="both", expand=True)
        self._preview_table.set_dataframe(self._app.current_df)

    def _render_recent_files_strip(self, pad_x: int) -> None:
        recent = self._app.config.get_recent_files()[:5]
        card = Card(self, self._theme, subtle=False, corner_radius=10)
        card.pack(fill="x", padx=pad_x, pady=(0, 24))

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 10))

        ctk.CTkLabel(
            top,
            text="Recently Opened Files",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(side="left")

        if recent:
            GhostButton(
                top,
                self._theme,
                text="View All",
                command=lambda: self._app.navigate("recent"),
                height=30,
            ).pack(side="right")

        if not recent:
            ctk.CTkLabel(
                card,
                text="No recent files yet. Imported spreadsheets will appear here for quick access.",
                font=self._theme.font(12, "normal"),
                text_color=self._theme.color("text_muted"),
            ).pack(anchor="w", padx=18, pady=(0, 16))
            return

        for idx, entry in enumerate(recent):
            row = ctk.CTkFrame(
                card,
                fg_color=self._theme.color("bg_subtle") if idx % 2 == 0 else "transparent",
                corner_radius=6,
            )
            row.pack(fill="x", padx=14, pady=2)

            left = ctk.CTkFrame(row, fg_color="transparent")
            left.pack(side="left", fill="x", expand=True, padx=10, pady=8)

            ctk.CTkLabel(
                left,
                text=entry.get("name", "Unknown file"),
                font=self._theme.font(13, "bold"),
                text_color=self._theme.color("text_primary"),
                anchor="w",
            ).pack(anchor="w")

            ctk.CTkLabel(
                left,
                text=f"{entry.get('file_type', '')}  •  {entry.get('last_opened', '')}  •  {truncate_text(entry.get('path', ''), 65)}",
                font=self._theme.font(11, "normal"),
                text_color=self._theme.color("text_muted"),
                anchor="w",
            ).pack(anchor="w")

            SecondaryButton(
                row,
                self._theme,
                text="Open",
                command=lambda p=entry["path"]: self._app.import_file_from_path(p),
                width=76,
                height=30,
            ).pack(side="right", padx=10)

        ctk.CTkFrame(card, height=8, fg_color="transparent").pack()
