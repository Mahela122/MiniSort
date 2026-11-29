"""Data Filtering Page supporting text, numeric, date, and multi-condition filters."""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

import customtkinter as ctk

from core.data_detector import get_column_type_map
from core.filter_engine import describe_filters, filter_dataframe, get_operators_for_type
from core.models import FilterCondition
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
from utils.constants import COL_TYPE_DATE, COL_TYPE_NUMERIC
from utils.helpers import format_int

if TYPE_CHECKING:
    from ui.main_window import MainWindow


class FilteringPage(ctk.CTkScrollableFrame):
    """Multi-condition filtering workflow that preserves the original imported dataset."""

    def __init__(self, master: ctk.CTkBaseClass, app: MainWindow) -> None:
        super().__init__(master, fg_color=app.theme.color("bg_app"), corner_radius=0)
        self._app = app
        self._theme = app.theme
        self._filter_specs: list[dict[str, object]] = []
        self._dataset_token = ""
        self._pre_filter_df = None
        self._match_mode = "Match All (AND)"
        self._conditions_box: ctk.CTkFrame | None = None
        self._preview_table: DataTable | None = None
        self.refresh()

    def _current_token(self) -> str:
        s = self._app.dataset_summary
        if s is None:
            return ""
        return f"{s.file_path}|{s.sheet_name}|{','.join(c.name for c in s.column_infos)}"

    def _ensure_default_filter(self) -> None:
        summary = self._app.dataset_summary
        if summary is None or not summary.column_infos:
            self._filter_specs = []
            return
        type_map = get_column_type_map(summary)
        cols = [c.name for c in summary.column_infos]
        token = self._current_token()
        if token != self._dataset_token or not self._filter_specs:
            self._dataset_token = token
            self._pre_filter_df = None
            first_col = cols[0]
            ops = get_operators_for_type(type_map.get(first_col, "Text"))
            self._filter_specs = [
                {
                    "column": first_col,
                    "operator": ops[0],
                    "value": "",
                    "value2": "",
                    "case_sensitive": False,
                }
            ]
        else:
            valid_specs = [sp for sp in self._filter_specs if sp["column"] in cols]
            if not valid_specs:
                first_col = cols[0]
                ops = get_operators_for_type(type_map.get(first_col, "Text"))
                valid_specs = [
                    {
                        "column": first_col,
                        "operator": ops[0],
                        "value": "",
                        "value2": "",
                        "case_sensitive": False,
                    }
                ]
            self._filter_specs = valid_specs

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
                title="Import a file to filter records",
                description="Filter rows by text, numeric ranges, or dates without ever changing your original file.",
                button_text="Import Spreadsheet",
                on_action=self._app.prompt_import_file,
                icon_name="filter",
            ).pack(fill="both", expand=True)
            return

        self._ensure_default_filter()
        summary = self._app.dataset_summary
        orig_rows = len(self._app.original_df) if self._app.original_df is not None else summary.total_rows

        header = SectionHeader(
            self,
            self._theme,
            title="Filter Data",
            subtitle="Narrow down your spreadsheet using text, numeric, or date conditions. Your original data stays safe.",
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
            text="Export Filtered Data",
            icon_name="export",
            command=self._app.open_export_dialog,
            height=34,
        ).pack(side="left")

        # Filter builder card
        builder = Card(self, self._theme, subtle=False, corner_radius=10)
        builder.pack(fill="x", padx=pad_x, pady=(0, 14))

        top = ctk.CTkFrame(builder, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 10))

        ctk.CTkLabel(
            top,
            text="Filter Conditions",
            font=self._theme.font(15, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(side="left")

        top_right = ctk.CTkFrame(top, fg_color="transparent")
        top_right.pack(side="right")

        match_toggle = SegmentedToggle(
            top_right,
            self._theme,
            options=["Match All (AND)", "Match Any (OR)"],
            initial=self._match_mode,
            command=self._on_match_mode,
            height=32,
        )
        match_toggle.pack(side="left", padx=(0, 10))

        SecondaryButton(
            top_right,
            self._theme,
            text="Add Filter",
            icon_name="plus",
            command=self._add_filter,
            height=32,
        ).pack(side="left")

        self._conditions_box = ctk.CTkFrame(builder, fg_color="transparent")
        self._conditions_box.pack(fill="x", padx=18, pady=(0, 12))
        self._render_filter_rows()

        # Action bar
        actions = ctk.CTkFrame(builder, fg_color="transparent")
        actions.pack(fill="x", padx=18, pady=(0, 16))

        PrimaryButton(
            actions,
            self._theme,
            text="Apply Filters",
            icon_name="filter",
            command=self._apply_filters,
            width=155,
            height=40,
        ).pack(side="left")

        SecondaryButton(
            actions,
            self._theme,
            text="Clear Filters & Show All Rows",
            command=self._clear_filters,
            height=40,
        ).pack(side="left", padx=(10, 0))

        ctk.CTkLabel(
            actions,
            text=f"Showing {format_int(summary.total_rows)} of {format_int(orig_rows)} total original records",
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
        ).pack(side="right")

        # Embedded preview table
        preview_wrap = ctk.CTkFrame(self, fg_color="transparent", height=360)
        preview_wrap.pack(fill="x", padx=pad_x, pady=(0, 22))
        preview_wrap.pack_propagate(False)

        self._preview_table = DataTable(
            preview_wrap,
            self._theme,
            page_size=self._app.get_preview_page_size(),
            title="Filtered Results Preview",
        )
        self._preview_table.pack(fill="both", expand=True)
        self._preview_table.set_dataframe(self._app.current_df)

    def _on_match_mode(self, mode: str) -> None:
        self._match_mode = mode

    def _render_filter_rows(self) -> None:
        if self._conditions_box is None or self._app.dataset_summary is None:
            return
        for child in self._conditions_box.winfo_children():
            child.destroy()

        cols = [c.name for c in self._app.dataset_summary.column_infos]
        type_map = get_column_type_map(self._app.dataset_summary)

        for idx, spec in enumerate(self._filter_specs):
            col_name = str(spec["column"])
            col_type = type_map.get(col_name, "Text")
            ops = get_operators_for_type(col_type)
            if str(spec["operator"]) not in ops:
                spec["operator"] = ops[0]

            row_card = Card(self._conditions_box, self._theme, subtle=True, corner_radius=8)
            row_card.pack(fill="x", pady=4)

            inner = ctk.CTkFrame(row_card, fg_color="transparent")
            inner.pack(fill="x", padx=12, pady=8)

            # Column dropdown
            col_var = tk.StringVar(value=col_name)

            def _on_col(chosen: str, r: int = idx) -> None:
                new_type = type_map.get(chosen, "Text")
                new_ops = get_operators_for_type(new_type)
                self._filter_specs[r]["column"] = chosen
                self._filter_specs[r]["operator"] = new_ops[0]
                self._filter_specs[r]["value"] = ""
                self._filter_specs[r]["value2"] = ""
                self._render_filter_rows()

            ctk.CTkOptionMenu(
                inner,
                values=cols,
                variable=col_var,
                command=_on_col,
                width=165,
                height=34,
                font=self._theme.font(12, "normal"),
                fg_color=self._theme.color("bg_surface"),
                button_color=self._theme.color("bg_hover"),
                button_hover_color=self._theme.color("bg_active_subtle"),
                text_color=self._theme.color("text_primary"),
                dropdown_fg_color=self._theme.color("bg_surface"),
                dropdown_hover_color=self._theme.color("bg_hover"),
                dropdown_text_color=self._theme.color("text_primary"),
            ).pack(side="left", padx=(0, 6))

            # Operator dropdown
            op_var = tk.StringVar(value=str(spec["operator"]))

            def _on_op(chosen: str, r: int = idx) -> None:
                self._filter_specs[r]["operator"] = chosen
                self._render_filter_rows()

            ctk.CTkOptionMenu(
                inner,
                values=ops,
                variable=op_var,
                command=_on_op,
                width=138,
                height=34,
                font=self._theme.font(12, "normal"),
                fg_color=self._theme.color("bg_surface"),
                button_color=self._theme.color("bg_hover"),
                button_hover_color=self._theme.color("bg_active_subtle"),
                text_color=self._theme.color("text_primary"),
                dropdown_fg_color=self._theme.color("bg_surface"),
                dropdown_hover_color=self._theme.color("bg_hover"),
                dropdown_text_color=self._theme.color("text_primary"),
            ).pack(side="left", padx=(0, 6))

            # Value entry (and optional second entry for Between)
            placeholder_1 = (
                "YYYY-MM-DD"
                if col_type == COL_TYPE_DATE
                else ("Enter number (e.g. 50000)" if col_type == COL_TYPE_NUMERIC else "Enter text...")
            )
            val1_var = tk.StringVar(value=str(spec["value"]))
            val1_var.trace_add("write", lambda *_a, r=idx, v=val1_var: self._set_val(r, "value", v.get()))
            e1 = ctk.CTkEntry(
                inner,
                textvariable=val1_var,
                placeholder_text=placeholder_1,
                width=130 if str(spec["operator"]) == "Between" else 200,
                height=34,
                font=self._theme.font(12, "normal"),
            )
            e1.pack(side="left", padx=(0, 6))

            if str(spec["operator"]) == "Between":
                ctk.CTkLabel(
                    inner,
                    text="and",
                    font=self._theme.font(12, "normal"),
                    text_color=self._theme.color("text_secondary"),
                ).pack(side="left", padx=(0, 6))

                placeholder_2 = "YYYY-MM-DD" if col_type == COL_TYPE_DATE else "Upper limit"
                val2_var = tk.StringVar(value=str(spec["value2"]))
                val2_var.trace_add("write", lambda *_a, r=idx, v=val2_var: self._set_val(r, "value2", v.get()))
                ctk.CTkEntry(
                    inner,
                    textvariable=val2_var,
                    placeholder_text=placeholder_2,
                    width=130,
                    height=34,
                    font=self._theme.font(12, "normal"),
                ).pack(side="left", padx=(0, 6))

            if len(self._filter_specs) > 1:
                SecondaryButton(
                    inner,
                    self._theme,
                    text="×",
                    command=lambda r=idx: self._remove_filter(r),
                    width=32,
                    height=32,
                ).pack(side="right")

    def _set_val(self, idx: int, field: str, val: str) -> None:
        if 0 <= idx < len(self._filter_specs):
            self._filter_specs[idx][field] = val

    def _add_filter(self) -> None:
        if self._app.dataset_summary is None:
            return
        cols = [c.name for c in self._app.dataset_summary.column_infos]
        type_map = get_column_type_map(self._app.dataset_summary)
        chosen = cols[len(self._filter_specs) % len(cols)]
        ops = get_operators_for_type(type_map.get(chosen, "Text"))
        self._filter_specs.append(
            {
                "column": chosen,
                "operator": ops[0],
                "value": "",
                "value2": "",
                "case_sensitive": False,
            }
        )
        self._render_filter_rows()

    def _remove_filter(self, idx: int) -> None:
        if len(self._filter_specs) > 1 and 0 <= idx < len(self._filter_specs):
            self._filter_specs.pop(idx)
            self._render_filter_rows()

    def _apply_filters(self) -> None:
        if not self._app.has_dataset() or self._app.current_df is None or self._app.dataset_summary is None:
            return

        conditions = [
            FilterCondition(
                column=str(sp["column"]),
                operator=str(sp["operator"]),
                value=str(sp["value"]),
                value2=str(sp["value2"]),
                case_sensitive=bool(sp.get("case_sensitive", False)),
            )
            for sp in self._filter_specs
        ]

        match_all = "AND" in self._match_mode
        type_map = get_column_type_map(self._app.dataset_summary)
        # Preserve the non-filtered dataset state so editing filter values re-filters cleanly
        last_op = self._app.history.last_operation
        if last_op is None or last_op.category != "filter" or self._pre_filter_df is None:
            self._pre_filter_df = self._app.current_df.copy(deep=True)
        source_df = self._pre_filter_df

        def _work():
            return filter_dataframe(source_df, conditions=conditions, column_types=type_map, match_all=match_all)

        def _done(filtered_df) -> None:
            desc = describe_filters(conditions, match_all=match_all)
            self._app.commit_dataset_change(filtered_df, description=desc, category="filter")
            if len(filtered_df) == 0:
                show_alert_dialog(
                    self._app,
                    self._theme,
                    "No Matching Records",
                    "No rows matched your filter criteria. You can click 'Clear Filters & Show All Rows' or 'Undo' to bring back all records.",
                )

        self._app.run_in_background(
            title="Filtering dataset...",
            detail="Finding rows that match your filter rules.",
            work_fn=_work,
            on_success=_done,
            error_context="filtering the dataset",
        )

    def _clear_filters(self) -> None:
        if not self._app.has_dataset():
            return
        restore_df = self._pre_filter_df
        self._pre_filter_df = None
        self._dataset_token = ""
        self._ensure_default_filter()
        if restore_df is not None:
            self._app.commit_dataset_change(
                restore_df.copy(deep=True),
                description="Cleared active filters",
                category="import",
            )
        else:
            self._app.restore_original_dataset()
