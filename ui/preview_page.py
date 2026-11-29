"""Full Spreadsheet Preview, Column Type Inspector, and Before & After Comparison Page."""

from __future__ import annotations

from typing import TYPE_CHECKING

import customtkinter as ctk

from ui.components import (
    Card,
    DataTable,
    EmptyState,
    PrimaryButton,
    SecondaryButton,
    SectionHeader,
    SegmentedToggle,
)
from utils.helpers import format_int

if TYPE_CHECKING:
    from ui.main_window import MainWindow


class PreviewPage(ctk.CTkFrame):
    """Provides full dataset preview, column type summary/editing, and Before & After comparison."""

    def __init__(self, master: ctk.CTkBaseClass, app: MainWindow) -> None:
        super().__init__(master, fg_color=app.theme.color("bg_app"), corner_radius=0)
        self._app = app
        self._theme = app.theme
        self._mode = "Data Preview"  # "Data Preview" | "Before & After"
        self.refresh()

    def set_mode(self, mode: str) -> None:
        self._mode = "Before & After" if mode == "Before & After" else "Data Preview"
        self.refresh()

    def refresh(self) -> None:
        for child in self.winfo_children():
            child.destroy()

        pad_x = 28

        if not self._app.has_dataset():
            wrap = ctk.CTkFrame(self, fg_color="transparent")
            wrap.pack(fill="both", expand=True, padx=pad_x, pady=24)
            EmptyState(
                wrap,
                self._theme,
                title="No dataset loaded yet",
                description="Import a CSV or Excel file to preview its rows, inspect column types and compare before and after changes.",
                button_text="Import Spreadsheet",
                on_action=self._app.prompt_import_file,
                icon_name="table",
            ).pack(fill="both", expand=True)
            return

        # Top header with mode toggle
        header = SectionHeader(
            self,
            self._theme,
            title="Data Preview & Comparison",
            subtitle="Inspect your dataset, review detected column types, or compare before and after any operation.",
        )
        header.pack(fill="x", padx=pad_x, pady=(20, 12))

        toggle = SegmentedToggle(
            header.actions_frame,
            self._theme,
            options=["Data Preview", "Before & After"],
            initial=self._mode,
            command=self._on_toggle_mode,
            height=36,
        )
        toggle.pack(side="right")

        if self._mode == "Before & After":
            self._render_comparison(pad_x)
        else:
            self._render_preview(pad_x)

    def _on_toggle_mode(self, mode: str) -> None:
        self._mode = mode
        self.refresh()

    def _render_preview(self, pad_x: int) -> None:
        summary = self._app.dataset_summary
        assert summary is not None

        # Column types quick bar
        info_card = Card(self, self._theme, subtle=True, corner_radius=10)
        info_card.pack(fill="x", padx=pad_x, pady=(0, 12))

        top = ctk.CTkFrame(info_card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 8))

        sheet_suffix = f"  •  Sheet: {summary.sheet_name}" if summary.sheet_name else ""
        ctk.CTkLabel(
            top,
            text=(
                f"{summary.file_name}{sheet_suffix}   •   "
                f"{format_int(summary.total_rows)} rows  ×  {format_int(summary.total_columns)} columns"
            ),
            font=self._theme.font(13, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(side="left")

        btns = ctk.CTkFrame(top, fg_color="transparent")
        btns.pack(side="right")

        if len(self._app.available_sheets) > 1:
            SecondaryButton(
                btns,
                self._theme,
                text="Switch Worksheet",
                command=self._app.prompt_switch_worksheet,
                height=32,
            ).pack(side="left", padx=(0, 8))

        PrimaryButton(
            btns,
            self._theme,
            text="Adjust Column Types",
            command=self._app.open_column_type_inspector,
            height=32,
        ).pack(side="left")

        # Horizontal chip list of detected column types
        chips = ctk.CTkScrollableFrame(
            info_card,
            orientation="horizontal",
            height=40,
            fg_color="transparent",
        )
        chips.pack(fill="x", padx=10, pady=(0, 8))

        for info in summary.column_infos:
            badge_bg = (
                self._theme.color("badge_dark_bg")
                if info.override_type
                else self._theme.color("bg_surface")
            )
            badge_fg = (
                self._theme.color("badge_dark_fg")
                if info.override_type
                else self._theme.color("text_primary")
            )
            chip = ctk.CTkFrame(
                chips,
                fg_color=badge_bg,
                border_color=self._theme.color("border"),
                border_width=1,
                corner_radius=6,
            )
            chip.pack(side="left", padx=4, pady=2)
            label_text = f"{info.name}: {info.effective_type}"
            if info.override_type:
                label_text += " *"
            ctk.CTkLabel(
                chip,
                text=label_text,
                font=self._theme.font(11, "bold" if info.override_type else "normal"),
                text_color=badge_fg,
            ).pack(padx=10, pady=4)

        # Full paginated DataTable
        table = DataTable(
            self,
            self._theme,
            page_size=self._app.get_preview_page_size(),
            title="Full Dataset Preview",
        )
        table.pack(fill="both", expand=True, padx=pad_x, pady=(0, 18))
        table.set_dataframe(self._app.current_df)

    def _render_comparison(self, pad_x: int) -> None:
        orig_df = self._app.original_df
        curr_df = self._app.current_df
        last_op = self._app.history.last_operation
        assert orig_df is not None and curr_df is not None

        # Operation banner
        banner = Card(self, self._theme, subtle=True, corner_radius=10)
        banner.pack(fill="x", padx=pad_x, pady=(0, 12))

        b_row = ctk.CTkFrame(banner, fg_color="transparent")
        b_row.pack(fill="x", padx=16, pady=12)

        left = ctk.CTkFrame(b_row, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)

        op_desc = last_op.description if last_op else "Original dataset loaded (no changes yet)"
        ctk.CTkLabel(
            left,
            text=f"Last Operation: {op_desc}",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
            anchor="w",
        ).pack(anchor="w")

        row_delta = len(curr_df) - len(orig_df)
        col_delta = len(curr_df.columns) - len(orig_df.columns)
        delta_parts = [
            f"Original: {format_int(len(orig_df))} rows × {format_int(len(orig_df.columns))} cols",
            f"Processed: {format_int(len(curr_df))} rows × {format_int(len(curr_df.columns))} cols",
        ]
        if row_delta != 0:
            sign = "+" if row_delta > 0 else ""
            delta_parts.append(f"Row difference: {sign}{format_int(row_delta)}")
        if col_delta != 0:
            sign = "+" if col_delta > 0 else ""
            delta_parts.append(f"Column difference: {sign}{format_int(col_delta)}")

        ctk.CTkLabel(
            left,
            text="   •   ".join(delta_parts),
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        right = ctk.CTkFrame(b_row, fg_color="transparent")
        right.pack(side="right")

        undo_btn = SecondaryButton(
            right,
            self._theme,
            text="Return to Previous Step",
            icon_name="undo",
            command=self._app.undo_operation,
            height=34,
        )
        undo_btn.configure(state="normal" if self._app.history.can_undo else "disabled")
        undo_btn.pack(side="left", padx=(0, 8))

        restore_btn = SecondaryButton(
            right,
            self._theme,
            text="Restore Original",
            command=self._app.restore_original_dataset,
            height=34,
        )
        restore_btn.configure(state="normal" if self._app.history.is_modified else "disabled")
        restore_btn.pack(side="left", padx=(0, 8))

        PrimaryButton(
            right,
            self._theme,
            text="Export Processed",
            icon_name="export",
            command=self._app.open_export_dialog,
            height=34,
        ).pack(side="left")

        # Side-by-side comparison tables
        split = ctk.CTkFrame(self, fg_color="transparent")
        split.pack(fill="both", expand=True, padx=pad_x, pady=(0, 18))
        split.grid_columnconfigure(0, weight=1, uniform="cmp")
        split.grid_columnconfigure(1, weight=1, uniform="cmp")
        split.grid_rowconfigure(0, weight=1)

        page_size = min(self._app.get_preview_page_size(), 100)

        orig_table = DataTable(
            split,
            self._theme,
            page_size=page_size,
            title=f"Original Dataset ({format_int(len(orig_df))} rows × {format_int(len(orig_df.columns))} cols)",
            compact=True,
        )
        orig_table.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        orig_table.set_dataframe(orig_df)

        proc_table = DataTable(
            split,
            self._theme,
            page_size=page_size,
            title=f"Processed Dataset ({format_int(len(curr_df))} rows × {format_int(len(curr_df.columns))} cols)",
            compact=True,
        )
        proc_table.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        proc_table.set_dataframe(curr_df)
