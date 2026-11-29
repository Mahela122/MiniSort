"""Smart Sorting & Multi-Column Sorting Page with local sort suggestions."""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

import customtkinter as ctk

from core.data_detector import get_column_type_map
from core.models import SortCondition
from core.sorting_engine import describe_sort_conditions, sort_dataframe, suggest_sort_columns
from ui.components import (
    Card,
    DataTable,
    EmptyState,
    PrimaryButton,
    SecondaryButton,
    SectionHeader,
    SegmentedToggle,
    show_alert_dialog,
)
from utils.helpers import format_int

if TYPE_CHECKING:
    from ui.main_window import MainWindow


class SortingPage(ctk.CTkScrollableFrame):
    """Guided single-column and multi-column sorting workflow with intelligent local suggestions."""

    def __init__(self, master: ctk.CTkBaseClass, app: MainWindow) -> None:
        super().__init__(master, fg_color=app.theme.color("bg_app"), corner_radius=0)
        self._app = app
        self._theme = app.theme
        self._condition_specs: list[dict[str, object]] = []
        self._dataset_token: str = ""
        self._case_insensitive_var = tk.BooleanVar(value=True)
        self._na_toggle: SegmentedToggle | None = None
        self._conditions_box: ctk.CTkFrame | None = None
        self._status_lbl: ctk.CTkLabel | None = None
        self._preview_table: DataTable | None = None
        self.refresh()

    def _current_token(self) -> str:
        s = self._app.dataset_summary
        if s is None:
            return ""
        return f"{s.file_path}|{s.sheet_name}|{','.join(c.name for c in s.column_infos)}"

    def _ensure_default_condition(self) -> None:
        summary = self._app.dataset_summary
        if summary is None or not summary.column_infos:
            self._condition_specs = []
            return

        valid_cols = [c.name for c in summary.column_infos]
        token = self._current_token()
        if token != self._dataset_token:
            self._dataset_token = token
            suggestions = suggest_sort_columns(summary.column_infos, max_suggestions=1)
            default_col = suggestions[0][0] if suggestions else valid_cols[0]
            default_asc = self._app.config.get("default_sort_order", "Ascending") == "Ascending"
            self._condition_specs = [{"column": default_col, "ascending": default_asc}]
        else:
            # Keep only columns that still exist after cleaning (e.g. removed empty cols)
            cleaned = [spec for spec in self._condition_specs if spec["column"] in valid_cols]
            if not cleaned:
                default_asc = self._app.config.get("default_sort_order", "Ascending") == "Ascending"
                cleaned = [{"column": valid_cols[0], "ascending": default_asc}]
            self._condition_specs = cleaned

    def refresh(self) -> None:
        for child in self.winfo_children():
            child.destroy()

        pad_x = 28

        if not self._app.has_dataset() or self._app.dataset_summary is None:
            wrap = ctk.CTkFrame(self, fg_color="transparent", height=540)
            wrap.pack(fill="both", expand=True, padx=pad_x, pady=24)
            wrap.pack_propagate(False)
            EmptyState(
                wrap,
                self._theme,
                title="Import a file to start sorting",
                description="Once you import a CSV or Excel file, MiniSort lists all your columns and helps you sort entire rows cleanly.",
                button_text="Import Spreadsheet",
                on_action=self._app.prompt_import_file,
                icon_name="sort",
            ).pack(fill="both", expand=True)
            return

        self._ensure_default_condition()
        summary = self._app.dataset_summary

        header = SectionHeader(
            self,
            self._theme,
            title="Sort Data",
            subtitle="Complete rows always stay together. Sort by numbers, names, or dates — with one or multiple columns.",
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
            text="Export Sorted Data",
            icon_name="export",
            command=self._app.open_export_dialog,
            height=34,
        ).pack(side="left")

        # Smart Sort Suggestions card (Section 10)
        suggestions = suggest_sort_columns(summary.column_infos, max_suggestions=5)
        if suggestions:
            sug_card = Card(self, self._theme, subtle=True, corner_radius=10)
            sug_card.pack(fill="x", padx=pad_x, pady=(0, 14))

            ctk.CTkLabel(
                sug_card,
                text="Smart Sort Suggestions  (click a column to select it)",
                font=self._theme.font(12, "bold"),
                text_color=self._theme.color("text_primary"),
            ).pack(anchor="w", padx=16, pady=(12, 8))

            chips_grid = ctk.CTkFrame(sug_card, fg_color="transparent")
            chips_grid.pack(fill="x", padx=16, pady=(0, 12))
            cols_per_row = 3
            for c_i in range(cols_per_row):
                chips_grid.grid_columnconfigure(c_i, weight=1, uniform="sug_chips")

            for s_idx, (col_name, reason) in enumerate(suggestions):
                btn = SecondaryButton(
                    chips_grid,
                    self._theme,
                    text=f"{col_name}  •  {reason}",
                    command=lambda c=col_name: self._apply_suggestion(c),
                    height=32,
                )
                btn.grid(
                    row=s_idx // cols_per_row,
                    column=s_idx % cols_per_row,
                    sticky="ew",
                    padx=(0 if s_idx % cols_per_row == 0 else 6, 0),
                    pady=3,
                )

        # Main Guided Sorting Card (Sections 9 & 11)
        sort_card = Card(self, self._theme, subtle=False, corner_radius=10)
        sort_card.pack(fill="x", padx=pad_x, pady=(0, 14))

        top_prompt = ctk.CTkFrame(sort_card, fg_color="transparent")
        top_prompt.pack(fill="x", padx=18, pady=(16, 10))

        ctk.CTkLabel(
            top_prompt,
            text="What would you like to sort by?",
            font=self._theme.font(16, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(side="left")

        SecondaryButton(
            top_prompt,
            self._theme,
            text="Add Sort Level",
            icon_name="plus",
            command=self._add_condition,
            height=32,
        ).pack(side="right")

        # Conditions list container
        self._conditions_box = ctk.CTkFrame(sort_card, fg_color="transparent")
        self._conditions_box.pack(fill="x", padx=18, pady=(0, 12))
        self._render_conditions()

        # Sorting options strip (Missing values placement + Case-insensitive)
        opts_card = Card(sort_card, self._theme, subtle=True, corner_radius=8)
        opts_card.pack(fill="x", padx=18, pady=(0, 14))

        opts_inner = ctk.CTkFrame(opts_card, fg_color="transparent")
        opts_inner.pack(fill="x", padx=14, pady=10)

        ctk.CTkLabel(
            opts_inner,
            text="Missing values position:",
            font=self._theme.font(12, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(side="left", padx=(0, 10))

        default_na = self._app.config.get("default_missing_position", "At the end")
        self._na_toggle = SegmentedToggle(
            opts_inner,
            self._theme,
            options=["At the end", "At the beginning"],
            initial=default_na,
            height=32,
        )
        self._na_toggle.pack(side="left", padx=(0, 22))

        ctk.CTkCheckBox(
            opts_inner,
            text="Case-insensitive text sorting (A–Z ignores uppercase/lowercase)",
            variable=self._case_insensitive_var,
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_primary"),
        ).pack(side="left")

        # Primary Sort Action Row
        action_bar = ctk.CTkFrame(sort_card, fg_color="transparent")
        action_bar.pack(fill="x", padx=18, pady=(0, 16))

        PrimaryButton(
            action_bar,
            self._theme,
            text="Sort Data",
            icon_name="sort",
            command=self._run_sort,
            width=160,
            height=40,
        ).pack(side="left")

        SecondaryButton(
            action_bar,
            self._theme,
            text="Reset Conditions",
            command=self._reset_conditions,
            height=40,
        ).pack(side="left", padx=(10, 0))

        last_op = self._app.history.last_operation
        status_text = (
            f"Current state: {last_op.description}"
            if last_op and last_op.category == "sort"
            else f"Ready to sort {format_int(summary.total_rows)} rows across {format_int(summary.total_columns)} columns."
        )
        self._status_lbl = ctk.CTkLabel(
            action_bar,
            text=status_text,
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
        )
        self._status_lbl.pack(side="right")

        # Embedded live preview table
        preview_wrap = ctk.CTkFrame(self, fg_color="transparent", height=360)
        preview_wrap.pack(fill="x", padx=pad_x, pady=(0, 22))
        preview_wrap.pack_propagate(False)

        self._preview_table = DataTable(
            preview_wrap,
            self._theme,
            page_size=self._app.get_preview_page_size(),
            title="Sorted Dataset Preview",
        )
        self._preview_table.pack(fill="both", expand=True)
        self._preview_table.set_dataframe(self._app.current_df)

    def _render_conditions(self) -> None:
        if self._conditions_box is None or self._app.dataset_summary is None:
            return
        for child in self._conditions_box.winfo_children():
            child.destroy()

        col_names = [c.name for c in self._app.dataset_summary.column_infos]
        type_map = get_column_type_map(self._app.dataset_summary)

        for idx, spec in enumerate(self._condition_specs):
            row_card = Card(self._conditions_box, self._theme, subtle=True, corner_radius=8)
            row_card.pack(fill="x", pady=4)

            inner = ctk.CTkFrame(row_card, fg_color="transparent")
            inner.pack(fill="x", padx=12, pady=8)

            level_text = "Sort by" if idx == 0 else "Then by"
            ctk.CTkLabel(
                inner,
                text=level_text,
                font=self._theme.font(12, "bold"),
                text_color=self._theme.color("text_primary"),
                width=64,
                anchor="w",
            ).pack(side="left", padx=(0, 8))

            col_var = tk.StringVar(value=str(spec["column"]))

            def _on_col_change(chosen_col: str, row_index: int = idx) -> None:
                # Prevent duplicate sorting condition on the same column
                for other_idx, other_spec in enumerate(self._condition_specs):
                    if other_idx != row_index and other_spec["column"] == chosen_col:
                        show_alert_dialog(
                            self._app,
                            self._theme,
                            "Duplicate Sort Column",
                            f"'{chosen_col}' is already used in another sorting level. Please choose a different column.",
                        )
                        self._render_conditions()
                        return
                self._condition_specs[row_index]["column"] = chosen_col
                self._render_conditions()

            col_menu = ctk.CTkOptionMenu(
                inner,
                values=col_names,
                variable=col_var,
                command=_on_col_change,
                width=190,
                height=34,
                font=self._theme.font(13, "normal"),
                fg_color=self._theme.color("bg_surface"),
                button_color=self._theme.color("bg_hover"),
                button_hover_color=self._theme.color("bg_active_subtle"),
                text_color=self._theme.color("text_primary"),
                dropdown_fg_color=self._theme.color("bg_surface"),
                dropdown_hover_color=self._theme.color("bg_hover"),
                dropdown_text_color=self._theme.color("text_primary"),
            )
            col_menu.pack(side="left", padx=(0, 10))

            # Detected type pill
            ctype = type_map.get(str(spec["column"]), "Text")
            type_badge = ctk.CTkLabel(
                inner,
                text=ctype,
                width=68,
                height=26,
                corner_radius=6,
                fg_color=self._theme.color("bg_surface"),
                text_color=self._theme.color("text_secondary"),
                font=self._theme.font(11, "bold"),
            )
            type_badge.pack(side="left", padx=(0, 12))

            # Ascending / Descending monochrome toggle
            order_toggle = SegmentedToggle(
                inner,
                self._theme,
                options=["Ascending", "Descending"],
                initial="Ascending" if bool(spec["ascending"]) else "Descending",
                command=lambda val, r=idx: self._set_order(r, val),
                height=34,
            )
            order_toggle.pack(side="left", padx=(0, 10))

            # Reorder & remove controls for multi-column sorting (only create when >1 level)
            if len(self._condition_specs) > 1:
                ctrl = ctk.CTkFrame(inner, fg_color="transparent", width=0, height=0)
                ctrl.pack(side="right")

                up_btn = SecondaryButton(
                    ctrl,
                    self._theme,
                    text="↑",
                    command=lambda r=idx: self._move_condition(r, -1),
                    width=32,
                    height=30,
                )
                up_btn.configure(state="normal" if idx > 0 else "disabled")
                up_btn.pack(side="left", padx=2)

                dn_btn = SecondaryButton(
                    ctrl,
                    self._theme,
                    text="↓",
                    command=lambda r=idx: self._move_condition(r, 1),
                    width=32,
                    height=30,
                )
                dn_btn.configure(state="normal" if idx < len(self._condition_specs) - 1 else "disabled")
                dn_btn.pack(side="left", padx=2)

                SecondaryButton(
                    ctrl,
                    self._theme,
                    text="×",
                    command=lambda r=idx: self._remove_condition(r),
                    width=32,
                    height=30,
                ).pack(side="left", padx=(4, 0))

    def _apply_suggestion(self, column_name: str) -> None:
        default_asc = self._app.config.get("default_sort_order", "Ascending") == "Ascending"
        if not self._condition_specs:
            self._condition_specs = [{"column": column_name, "ascending": default_asc}]
        else:
            # Remove if already used in a lower level, then assign to primary level
            self._condition_specs = [
                spec for idx, spec in enumerate(self._condition_specs)
                if idx == 0 or spec["column"] != column_name
            ]
            self._condition_specs[0]["column"] = column_name
        self._render_conditions()

    def _set_order(self, idx: int, order_label: str) -> None:
        if 0 <= idx < len(self._condition_specs):
            self._condition_specs[idx]["ascending"] = order_label == "Ascending"

    def _add_condition(self) -> None:
        if self._app.dataset_summary is None:
            return
        all_cols = [c.name for c in self._app.dataset_summary.column_infos]
        used = {str(spec["column"]) for spec in self._condition_specs}
        unused = [c for c in all_cols if c not in used]
        if not unused:
            show_alert_dialog(
                self._app,
                self._theme,
                "All Columns Already Added",
                "Every column in this dataset is already included in your sort rules.",
            )
            return
        default_asc = self._app.config.get("default_sort_order", "Ascending") == "Ascending"
        self._condition_specs.append({"column": unused[0], "ascending": default_asc})
        self._render_conditions()

    def _remove_condition(self, idx: int) -> None:
        if len(self._condition_specs) > 1 and 0 <= idx < len(self._condition_specs):
            self._condition_specs.pop(idx)
            self._render_conditions()

    def _move_condition(self, idx: int, delta: int) -> None:
        new_idx = idx + delta
        if 0 <= idx < len(self._condition_specs) and 0 <= new_idx < len(self._condition_specs):
            self._condition_specs[idx], self._condition_specs[new_idx] = (
                self._condition_specs[new_idx],
                self._condition_specs[idx],
            )
            self._render_conditions()

    def _reset_conditions(self) -> None:
        self._dataset_token = ""
        self._ensure_default_condition()
        self._render_conditions()

    def _run_sort(self) -> None:
        if not self._app.has_dataset() or self._app.current_df is None or self._app.dataset_summary is None:
            return

        conditions = [
            SortCondition(column=str(spec["column"]), ascending=bool(spec["ascending"]))
            for spec in self._condition_specs
        ]
        na_pos = "first" if (self._na_toggle and self._na_toggle.get() == "At the beginning") else "last"
        case_ins = bool(self._case_insensitive_var.get())
        type_map = get_column_type_map(self._app.dataset_summary)
        source_df = self._app.current_df

        def _work():
            return sort_dataframe(
                source_df,
                conditions=conditions,
                column_types=type_map,
                na_position=na_pos,
                case_insensitive=case_ins,
            )

        def _done(sorted_df) -> None:
            desc = describe_sort_conditions(conditions)
            self._app.commit_dataset_change(sorted_df, description=desc, category="sort")

        self._app.run_in_background(
            title="Sorting dataset...",
            detail="Keeping all row values together while sorting.",
            work_fn=_work,
            on_success=_done,
            error_context="sorting the dataset",
        )
