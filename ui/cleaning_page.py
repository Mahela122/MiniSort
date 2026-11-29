"""Data Cleaning Page covering duplicates, empty rows/cols, missing values, extra spaces, and text casing."""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

import customtkinter as ctk

from core.cleaning_engine import (
    count_duplicates,
    format_text_case,
    get_missing_counts_by_column,
    remove_duplicates,
    remove_empty_columns,
    remove_empty_rows,
    remove_extra_spaces,
    replace_missing_values,
)
from core.data_detector import get_empty_columns
from ui.components import (
    Card,
    DataTable,
    EmptyState,
    PrimaryButton,
    SecondaryButton,
    SectionHeader,
    SegmentedToggle,
    StatTile,
    show_alert_dialog,
    show_confirm_dialog,
)
from utils.constants import COL_TYPE_TEXT
from utils.helpers import format_int

if TYPE_CHECKING:
    from ui.main_window import MainWindow


class CleaningPage(ctk.CTkScrollableFrame):
    """Beginner-friendly Data Cleaning workspace with confirmations and full Undo support."""

    def __init__(self, master: ctk.CTkBaseClass, app: MainWindow) -> None:
        super().__init__(master, fg_color=app.theme.color("bg_app"), corner_radius=0)
        self._app = app
        self._theme = app.theme

        self._dup_use_subset_var = tk.BooleanVar(value=False)
        self._dup_col_vars: dict[str, tk.BooleanVar] = {}
        self._dup_count_lbl: ctk.CTkLabel | None = None

        self._missing_col_var = tk.StringVar(value="All columns with missing values")
        self._missing_mode_var = tk.StringVar(value="Custom value")
        self._missing_custom_var = tk.StringVar(value="")

        self._space_col_var = tk.StringVar(value="All text columns")
        self._space_internal_var = tk.BooleanVar(value=True)

        self._case_col_var = tk.StringVar(value="All text columns")
        self._case_toggle: SegmentedToggle | None = None

        self.refresh()

    def refresh(self) -> None:
        for child in self.winfo_children():
            child.destroy()

        pad_x = 28

        if not self._app.has_dataset() or self._app.dataset_summary is None or self._app.current_df is None:
            wrap = ctk.CTkFrame(self, fg_color="transparent", height=540)
            wrap.pack(fill="both", expand=True, padx=pad_x, pady=24)
            wrap.pack_propagate(False)
            EmptyState(
                wrap,
                self._theme,
                title="Import a file to clean your data",
                description="Remove duplicate rows, delete empty rows or columns, fill missing cells, trim extra spaces and format text case safely.",
                button_text="Import Spreadsheet",
                on_action=self._app.prompt_import_file,
                icon_name="clean",
            ).pack(fill="both", expand=True)
            return

        df = self._app.current_df
        summary = self._app.dataset_summary
        all_cols = [c.name for c in summary.column_infos]
        text_cols = [c.name for c in summary.column_infos if c.effective_type == COL_TYPE_TEXT]
        empty_cols = get_empty_columns(df)
        missing_by_col = get_missing_counts_by_column(df)

        # Preserve or reset column checkbox vars for duplicate subset selection
        existing_cols = set(all_cols)
        self._dup_col_vars = {
            c: self._dup_col_vars.get(c, tk.BooleanVar(value=False))
            for c in all_cols
            if c in existing_cols
        }

        header = SectionHeader(
            self,
            self._theme,
            title="Clean Data",
            subtitle="Fix common spreadsheet issues safely. Your original source file is never changed and every step can be undone.",
        )
        header.pack(fill="x", padx=pad_x, pady=(20, 14))

        SecondaryButton(
            header.actions_frame,
            self._theme,
            text="Compare Before & After",
            icon_name="compare",
            command=self._app.open_compare_page,
            height=34,
        ).pack(side="left", padx=(0, 8))

        PrimaryButton(
            header.actions_frame,
            self._theme,
            text="Export Cleaned Data",
            icon_name="export",
            command=self._app.open_export_dialog,
            height=34,
        ).pack(side="left")

        # Live diagnostic summary tiles
        diag = ctk.CTkFrame(self, fg_color="transparent")
        diag.pack(fill="x", padx=pad_x, pady=(0, 16))
        for i in range(4):
            diag.grid_columnconfigure(i, weight=1, uniform="cdiag")

        StatTile(diag, self._theme, "Duplicate Rows", format_int(summary.duplicate_rows), subtle=True).grid(
            row=0, column=0, sticky="nsew", padx=(0, 8)
        )
        StatTile(diag, self._theme, "Empty Rows", format_int(summary.empty_rows), subtle=True).grid(
            row=0, column=1, sticky="nsew", padx=4
        )
        StatTile(diag, self._theme, "Empty Columns", format_int(len(empty_cols)), subtle=True).grid(
            row=0, column=2, sticky="nsew", padx=4
        )
        StatTile(diag, self._theme, "Missing Cells", format_int(summary.missing_values), subtle=True).grid(
            row=0, column=3, sticky="nsew", padx=(8, 0)
        )

        # 2-column grid of all 6 cleaning tools (A-F)
        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="x", padx=pad_x, pady=(0, 16))
        grid.grid_columnconfigure(0, weight=1, uniform="clean_grid")
        grid.grid_columnconfigure(1, weight=1, uniform="clean_grid")

        # A. Remove Duplicate Rows
        self._build_duplicates_card(grid, all_cols, summary.duplicate_rows).grid(
            row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 12)
        )

        # B & C. Remove Empty Rows & Remove Empty Columns
        self._build_empty_rows_cols_card(grid, summary.empty_rows, empty_cols).grid(
            row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 12)
        )

        # D. Missing Values
        self._build_missing_values_card(grid, all_cols, missing_by_col).grid(
            row=1, column=0, sticky="nsew", padx=(0, 8), pady=(0, 12)
        )

        # E & F. Extra Spaces + Text Formatting
        self._build_text_cleaning_card(grid, all_cols, text_cols).grid(
            row=1, column=1, sticky="nsew", padx=(8, 0), pady=(0, 12)
        )

        # Embedded preview table
        preview_wrap = ctk.CTkFrame(self, fg_color="transparent", height=340)
        preview_wrap.pack(fill="x", padx=pad_x, pady=(0, 22))
        preview_wrap.pack_propagate(False)

        table = DataTable(
            preview_wrap,
            self._theme,
            page_size=self._app.get_preview_page_size(),
            title="Current Dataset Preview",
        )
        table.pack(fill="both", expand=True)
        table.set_dataframe(df)

    def _build_duplicates_card(
        self,
        parent: ctk.CTkFrame,
        all_cols: list[str],
        full_dup_count: int,
    ) -> Card:
        card = Card(parent, self._theme, subtle=False, corner_radius=10)

        ctk.CTkLabel(
            card,
            text="A. Remove Duplicate Rows",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=16, pady=(14, 4))

        self._dup_count_lbl = ctk.CTkLabel(
            card,
            text=f"Detected {format_int(full_dup_count)} duplicate rows (matching all columns).",
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
        )
        self._dup_count_lbl.pack(anchor="w", padx=16, pady=(0, 10))

        subset_frame = ctk.CTkScrollableFrame(
            card,
            height=96,
            fg_color=self._theme.color("bg_subtle"),
            border_width=1,
            border_color=self._theme.color("border"),
            corner_radius=6,
        )

        def _update_dup_preview() -> None:
            if self._app.current_df is None or self._dup_count_lbl is None:
                return
            if self._dup_use_subset_var.get():
                chosen = [c for c, v in self._dup_col_vars.items() if v.get()]
                if not chosen:
                    self._dup_count_lbl.configure(text="Select one or more columns below to check for duplicates.")
                    return
                cnt = count_duplicates(self._app.current_df, subset=chosen)
                self._dup_count_lbl.configure(
                    text=f"Detected {format_int(cnt)} duplicate rows based on {len(chosen)} selected column(s)."
                )
            else:
                cnt = count_duplicates(self._app.current_df, subset=None)
                self._dup_count_lbl.configure(
                    text=f"Detected {format_int(cnt)} duplicate rows (matching all columns)."
                )

        def _toggle_subset() -> None:
            if self._dup_use_subset_var.get():
                subset_frame.pack(fill="x", padx=16, pady=(0, 10), before=btn_row)
            else:
                subset_frame.pack_forget()
            _update_dup_preview()

        ctk.CTkCheckBox(
            card,
            text="Check duplicates using specific columns only",
            variable=self._dup_use_subset_var,
            command=_toggle_subset,
            font=self._theme.font(12, "normal"),
        ).pack(anchor="w", padx=16, pady=(0, 10))

        for col in all_cols:
            ctk.CTkCheckBox(
                subset_frame,
                text=col,
                variable=self._dup_col_vars[col],
                command=_update_dup_preview,
                font=self._theme.font(12, "normal"),
            ).pack(anchor="w", padx=8, pady=3)

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(4, 14))

        PrimaryButton(
            btn_row,
            self._theme,
            text="Remove Duplicates",
            command=self._handle_remove_duplicates,
            height=36,
        ).pack(side="left")

        if self._dup_use_subset_var.get():
            subset_frame.pack(fill="x", padx=16, pady=(0, 10), before=btn_row)
            _update_dup_preview()

        return card

    def _build_empty_rows_cols_card(
        self,
        parent: ctk.CTkFrame,
        empty_rows: int,
        empty_cols: list[str],
    ) -> Card:
        card = Card(parent, self._theme, subtle=False, corner_radius=10)

        # B. Empty Rows
        ctk.CTkLabel(
            card,
            text="B. Remove Empty Rows",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            card,
            text=f"Detected {format_int(empty_rows)} completely empty rows.",
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
        ).pack(anchor="w", padx=16, pady=(0, 8))

        btn_rows = SecondaryButton(
            card,
            self._theme,
            text="Remove Empty Rows",
            command=self._handle_remove_empty_rows,
            height=34,
        )
        if empty_rows == 0:
            btn_rows.configure(state="disabled")
        btn_rows.pack(anchor="w", padx=16, pady=(0, 14))

        ctk.CTkFrame(card, height=1, fg_color=self._theme.color("border")).pack(fill="x", padx=16, pady=(0, 14))

        # C. Empty Columns
        ctk.CTkLabel(
            card,
            text="C. Remove Empty Columns",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=16, pady=(0, 4))

        cols_desc = (
            f"Detected {len(empty_cols)} completely empty column(s): {', '.join(empty_cols[:4])}"
            + ("..." if len(empty_cols) > 4 else "")
            if empty_cols
            else "No completely empty columns detected."
        )
        ctk.CTkLabel(
            card,
            text=cols_desc,
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
            wraplength=400,
            justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 8))

        btn_cols = SecondaryButton(
            card,
            self._theme,
            text="Remove Empty Columns",
            command=self._handle_remove_empty_columns,
            height=34,
        )
        if not empty_cols:
            btn_cols.configure(state="disabled")
        btn_cols.pack(anchor="w", padx=16, pady=(0, 14))

        return card

    def _build_missing_values_card(
        self,
        parent: ctk.CTkFrame,
        all_cols: list[str],
        missing_by_col: list[tuple[str, int]],
    ) -> Card:
        card = Card(parent, self._theme, subtle=False, corner_radius=10)

        ctk.CTkLabel(
            card,
            text="D. Missing Values",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=16, pady=(14, 4))

        if missing_by_col:
            summary_str = ", ".join(f"{col} ({format_int(cnt)})" for col, cnt in missing_by_col[:5])
            if len(missing_by_col) > 5:
                summary_str += f" + {len(missing_by_col) - 5} more"
            missing_desc = f"Missing cells by column: {summary_str}"
        else:
            missing_desc = "No missing cells detected in your dataset."

        ctk.CTkLabel(
            card,
            text=missing_desc,
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
            wraplength=420,
            justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 10))

        col_options = ["All columns with missing values"] + all_cols
        if self._missing_col_var.get() not in col_options:
            self._missing_col_var.set(col_options[0])

        ctk.CTkLabel(card, text="Target column", font=self._theme.font(11, "bold")).pack(anchor="w", padx=16)
        ctk.CTkOptionMenu(
            card,
            values=col_options,
            variable=self._missing_col_var,
            height=34,
            font=self._theme.font(12, "normal"),
            fg_color=self._theme.color("bg_subtle"),
            button_color=self._theme.color("bg_hover"),
            button_hover_color=self._theme.color("bg_active_subtle"),
            text_color=self._theme.color("text_primary"),
            dropdown_fg_color=self._theme.color("bg_surface"),
            dropdown_hover_color=self._theme.color("bg_hover"),
            dropdown_text_color=self._theme.color("text_primary"),
        ).pack(fill="x", padx=16, pady=(4, 10))

        mode_options = [
            "Empty text",
            "Custom value",
            "Numeric value",
            "Column average (numeric)",
            "Column median (numeric)",
        ]
        if self._missing_mode_var.get() not in mode_options:
            self._missing_mode_var.set("Custom value")

        ctk.CTkLabel(card, text="Replace missing cells with", font=self._theme.font(11, "bold")).pack(anchor="w", padx=16)

        val_entry = ctk.CTkEntry(
            card,
            textvariable=self._missing_custom_var,
            placeholder_text="Enter replacement value (e.g. Unknown or 0)",
            height=34,
            font=self._theme.font(12, "normal"),
        )

        def _toggle_entry(selected: str) -> None:
            if selected in ("Custom value", "Numeric value"):
                val_entry.configure(
                    placeholder_text="Enter a number (e.g. 0)" if selected == "Numeric value" else "Enter text (e.g. Unknown)"
                )
                if not val_entry.winfo_ismapped():
                    val_entry.pack(fill="x", padx=16, pady=(0, 10), before=apply_btn)
            else:
                val_entry.pack_forget()

        ctk.CTkOptionMenu(
            card,
            values=mode_options,
            variable=self._missing_mode_var,
            command=_toggle_entry,
            height=34,
            font=self._theme.font(12, "normal"),
            fg_color=self._theme.color("bg_subtle"),
            button_color=self._theme.color("bg_hover"),
            button_hover_color=self._theme.color("bg_active_subtle"),
            text_color=self._theme.color("text_primary"),
            dropdown_fg_color=self._theme.color("bg_surface"),
            dropdown_hover_color=self._theme.color("bg_hover"),
            dropdown_text_color=self._theme.color("text_primary"),
        ).pack(fill="x", padx=16, pady=(4, 10))

        apply_btn = PrimaryButton(
            card,
            self._theme,
            text="Replace Missing Values",
            command=self._handle_replace_missing,
            height=36,
        )
        if not missing_by_col:
            apply_btn.configure(state="disabled")
        apply_btn.pack(anchor="w", padx=16, pady=(0, 14))

        _toggle_entry(self._missing_mode_var.get())
        return card

    def _build_text_cleaning_card(
        self,
        parent: ctk.CTkFrame,
        all_cols: list[str],
        text_cols: list[str],
    ) -> Card:
        card = Card(parent, self._theme, subtle=False, corner_radius=10)
        target_options = ["All text columns"] + (text_cols if text_cols else all_cols)

        # E. Remove Extra Spaces
        ctk.CTkLabel(
            card,
            text="E. Remove Extra Spaces",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            card,
            text="Trim accidental leading and trailing spaces from text cells.",
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
        ).pack(anchor="w", padx=16, pady=(0, 8))

        if self._space_col_var.get() not in target_options:
            self._space_col_var.set(target_options[0])

        ctk.CTkOptionMenu(
            card,
            values=target_options,
            variable=self._space_col_var,
            height=32,
            font=self._theme.font(12, "normal"),
            fg_color=self._theme.color("bg_subtle"),
            button_color=self._theme.color("bg_hover"),
            button_hover_color=self._theme.color("bg_active_subtle"),
            text_color=self._theme.color("text_primary"),
            dropdown_fg_color=self._theme.color("bg_surface"),
            dropdown_hover_color=self._theme.color("bg_hover"),
            dropdown_text_color=self._theme.color("text_primary"),
        ).pack(fill="x", padx=16, pady=(0, 8))

        ctk.CTkCheckBox(
            card,
            text="Also normalize repeated spaces inside text",
            variable=self._space_internal_var,
            font=self._theme.font(12, "normal"),
        ).pack(anchor="w", padx=16, pady=(0, 8))

        SecondaryButton(
            card,
            self._theme,
            text="Remove Extra Spaces",
            command=self._handle_remove_spaces,
            height=34,
        ).pack(anchor="w", padx=16, pady=(0, 14))

        ctk.CTkFrame(card, height=1, fg_color=self._theme.color("border")).pack(fill="x", padx=16, pady=(0, 14))

        # F. Text Formatting
        ctk.CTkLabel(
            card,
            text="F. Text Formatting",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=16, pady=(0, 4))

        if self._case_col_var.get() not in target_options:
            self._case_col_var.set(target_options[0])

        ctk.CTkOptionMenu(
            card,
            values=target_options,
            variable=self._case_col_var,
            height=32,
            font=self._theme.font(12, "normal"),
            fg_color=self._theme.color("bg_subtle"),
            button_color=self._theme.color("bg_hover"),
            button_hover_color=self._theme.color("bg_active_subtle"),
            text_color=self._theme.color("text_primary"),
            dropdown_fg_color=self._theme.color("bg_surface"),
            dropdown_hover_color=self._theme.color("bg_hover"),
            dropdown_text_color=self._theme.color("text_primary"),
        ).pack(fill="x", padx=16, pady=(6, 8))

        self._case_toggle = SegmentedToggle(
            card,
            self._theme,
            options=["UPPERCASE", "lowercase", "Title Case"],
            initial="Title Case",
            height=34,
        )
        self._case_toggle.pack(fill="x", padx=16, pady=(0, 10))

        SecondaryButton(
            card,
            self._theme,
            text="Apply Text Formatting",
            command=self._handle_text_case,
            height=34,
        ).pack(anchor="w", padx=16, pady=(0, 14))

        return card

    # Action handlers with confirmation prompts
    def _handle_remove_duplicates(self) -> None:
        df = self._app.current_df
        if df is None:
            return
        subset = None
        if self._dup_use_subset_var.get():
            subset = [c for c, v in self._dup_col_vars.items() if v.get()]
            if not subset:
                show_alert_dialog(
                    self._app,
                    self._theme,
                    "Select Columns",
                    "Please select at least one column to check for duplicate records, or uncheck specific columns to check entire rows.",
                )
                return

        dup_count = count_duplicates(df, subset=subset)
        if dup_count == 0:
            show_alert_dialog(
                self._app,
                self._theme,
                "No Duplicates Found",
                "There are no duplicate rows matching your current selection.",
            )
            return

        scope_text = f"based on {', '.join(subset)}" if subset else "across all columns"
        confirmed = show_confirm_dialog(
            self._app,
            self._theme,
            title="Remove Duplicate Rows?",
            message=(
                f"This will remove {format_int(dup_count)} duplicate row(s) {scope_text}, keeping the first occurrence.\n\n"
                "Your original file on disk will not be modified and you can undo this action anytime."
            ),
            confirm_text="Remove Duplicates",
        )
        if not confirmed:
            return

        def _work():
            return remove_duplicates(df, subset=subset)

        def _done(res) -> None:
            cleaned_df, removed = res
            self._app.commit_dataset_change(
                cleaned_df,
                description=f"Removed {format_int(removed)} duplicate row(s)",
                category="clean",
            )

        self._app.run_in_background(
            title="Removing duplicates...",
            detail="Scanning and deduplicating records.",
            work_fn=_work,
            on_success=_done,
            error_context="removing duplicate rows",
        )

    def _handle_remove_empty_rows(self) -> None:
        df = self._app.current_df
        summary = self._app.dataset_summary
        if df is None or summary is None:
            return
        if summary.empty_rows == 0:
            show_alert_dialog(self._app, self._theme, "No Empty Rows", "No completely empty rows were found.")
            return

        if not show_confirm_dialog(
            self._app,
            self._theme,
            title="Remove Empty Rows?",
            message=f"Remove {format_int(summary.empty_rows)} completely empty row(s) from the dataset?",
            confirm_text="Remove Empty Rows",
        ):
            return

        def _work():
            return remove_empty_rows(df)

        def _done(res) -> None:
            cleaned_df, removed = res
            self._app.commit_dataset_change(
                cleaned_df,
                description=f"Removed {format_int(removed)} empty row(s)",
                category="clean",
            )

        self._app.run_in_background(
            title="Removing empty rows...",
            detail="Deleting completely blank rows.",
            work_fn=_work,
            on_success=_done,
            error_context="removing empty rows",
        )

    def _handle_remove_empty_columns(self) -> None:
        df = self._app.current_df
        if df is None:
            return
        empty_cols = get_empty_columns(df)
        if not empty_cols:
            show_alert_dialog(self._app, self._theme, "No Empty Columns", "No completely empty columns were found.")
            return

        if not show_confirm_dialog(
            self._app,
            self._theme,
            title="Remove Empty Columns?",
            message=(
                f"Remove {len(empty_cols)} completely empty column(s):\n"
                f"{', '.join(empty_cols)}?"
            ),
            confirm_text="Remove Columns",
        ):
            return

        def _work():
            return remove_empty_columns(df)

        def _done(res) -> None:
            cleaned_df, removed_cols = res
            self._app.commit_dataset_change(
                cleaned_df,
                description=f"Removed {len(removed_cols)} empty column(s)",
                category="clean",
            )

        self._app.run_in_background(
            title="Removing empty columns...",
            detail="Dropping columns with no values.",
            work_fn=_work,
            on_success=_done,
            error_context="removing empty columns",
        )

    def _handle_replace_missing(self) -> None:
        df = self._app.current_df
        if df is None:
            return

        col_choice = self._missing_col_var.get()
        target_cols = None if col_choice == "All columns with missing values" else [col_choice]

        mode_label = self._missing_mode_var.get()
        mode_map = {
            "Empty text": "empty_text",
            "Custom value": "custom_text",
            "Numeric value": "numeric_value",
            "Column average (numeric)": "column_mean",
            "Column median (numeric)": "column_median",
        }
        mode = mode_map.get(mode_label, "custom_text")
        custom_val = self._missing_custom_var.get()

        if mode == "custom_text" and custom_val == "":
            show_alert_dialog(
                self._app,
                self._theme,
                "Enter a Custom Value",
                "Please enter a custom replacement value, or choose 'Empty text' to fill with blank text.",
            )
            return

        if not show_confirm_dialog(
            self._app,
            self._theme,
            title="Replace Missing Values?",
            message=f"Replace missing cells in '{col_choice}' using '{mode_label}'?",
            confirm_text="Replace Values",
        ):
            return

        def _work():
            return replace_missing_values(df, columns=target_cols, mode=mode, custom_value=custom_val)

        def _done(res) -> None:
            cleaned_df, replaced = res
            if replaced == 0:
                show_alert_dialog(
                    self._app,
                    self._theme,
                    "No Cells Updated",
                    "No matching missing cells were found for the chosen column and replacement type.",
                )
                return
            self._app.commit_dataset_change(
                cleaned_df,
                description=f"Replaced {format_int(replaced)} missing value(s)",
                category="clean",
            )

        self._app.run_in_background(
            title="Replacing missing values...",
            detail="Updating empty cells cleanly.",
            work_fn=_work,
            on_success=_done,
            error_context="replacing missing values",
        )

    def _handle_remove_spaces(self) -> None:
        df = self._app.current_df
        if df is None:
            return

        col_choice = self._space_col_var.get()
        target_cols = None if col_choice == "All text columns" else [col_choice]
        norm_internal = bool(self._space_internal_var.get())

        def _work():
            return remove_extra_spaces(df, columns=target_cols, normalize_internal=norm_internal)

        def _done(res) -> None:
            cleaned_df, modified = res
            if modified == 0:
                show_alert_dialog(
                    self._app,
                    self._theme,
                    "Already Clean",
                    "No extra leading, trailing, or repeated spaces were found.",
                )
                return
            self._app.commit_dataset_change(
                cleaned_df,
                description=f"Trimmed extra spaces in {format_int(modified)} cell(s)",
                category="clean",
            )

        self._app.run_in_background(
            title="Cleaning extra spaces...",
            detail="Trimming unnecessary whitespace in text cells.",
            work_fn=_work,
            on_success=_done,
            error_context="removing extra spaces",
        )

    def _handle_text_case(self) -> None:
        df = self._app.current_df
        summary = self._app.dataset_summary
        if df is None or summary is None or self._case_toggle is None:
            return

        col_choice = self._case_col_var.get()
        if col_choice == "All text columns":
            target_cols = [c.name for c in summary.column_infos if c.effective_type == COL_TYPE_TEXT]
            if not target_cols:
                show_alert_dialog(self._app, self._theme, "No Text Columns", "There are no text columns to format.")
                return
        else:
            target_cols = [col_choice]

        toggle_val = self._case_toggle.get()
        mode_map = {"UPPERCASE": "upper", "lowercase": "lower", "Title Case": "title"}
        case_mode = mode_map[toggle_val]

        if not show_confirm_dialog(
            self._app,
            self._theme,
            title="Apply Text Formatting?",
            message=f"Convert text in '{col_choice}' to {toggle_val}?",
            confirm_text="Apply Formatting",
        ):
            return

        def _work():
            return format_text_case(df, columns=target_cols, case_mode=case_mode)

        def _done(res) -> None:
            cleaned_df, modified = res
            if modified == 0:
                show_alert_dialog(
                    self._app,
                    self._theme,
                    "No Changes Needed",
                    f"The selected text cells are already formatted as {toggle_val}.",
                )
                return
            self._app.commit_dataset_change(
                cleaned_df,
                description=f"Formatted {format_int(modified)} text cell(s) to {toggle_val}",
                category="clean",
            )

        self._app.run_in_background(
            title="Formatting text...",
            detail=f"Converting selected text to {toggle_val}.",
            work_fn=_work,
            on_success=_done,
            error_context="formatting text case",
        )
