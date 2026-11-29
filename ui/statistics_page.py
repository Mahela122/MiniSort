"""Data Statistics Page displaying clean monochrome statistic cards per column."""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

import customtkinter as ctk

from core.data_detector import get_column_type_map
from core.statistics_engine import compute_column_statistics
from ui.components import Card, EmptyState, SectionHeader, StatTile
from utils.helpers import format_int, truncate_text

if TYPE_CHECKING:
    from ui.main_window import MainWindow


class StatisticsPage(ctk.CTkScrollableFrame):
    """Displays numeric, text, and date summary statistics in clean black-and-white cards."""

    def __init__(self, master: ctk.CTkBaseClass, app: MainWindow) -> None:
        super().__init__(master, fg_color=app.theme.color("bg_app"), corner_radius=0)
        self._app = app
        self._theme = app.theme
        self._selected_col: str | None = None
        self._stats_container: ctk.CTkFrame | None = None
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
                title="Import a file to view statistics",
                description="Inspect totals, averages, minimums, maximums, date spans and most frequent text values in simple cards.",
                button_text="Import Spreadsheet",
                on_action=self._app.prompt_import_file,
                icon_name="stats",
            ).pack(fill="both", expand=True)
            return

        summary = self._app.dataset_summary
        cols = [c.name for c in summary.column_infos]
        if not cols:
            return
        if self._selected_col not in cols:
            self._selected_col = cols[0]

        header = SectionHeader(
            self,
            self._theme,
            title="Data Statistics",
            subtitle="Choose any column to view clear summary statistics tailored to its data type.",
        )
        header.pack(fill="x", padx=pad_x, pady=(20, 14))

        # Column selector card
        sel_card = Card(self, self._theme, subtle=False, corner_radius=10)
        sel_card.pack(fill="x", padx=pad_x, pady=(0, 14))

        sel_row = ctk.CTkFrame(sel_card, fg_color="transparent")
        sel_row.pack(fill="x", padx=18, pady=14)

        ctk.CTkLabel(
            sel_row,
            text="Select Column:",
            font=self._theme.font(13, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(side="left", padx=(0, 12))

        col_var = tk.StringVar(value=self._selected_col)

        def _on_select(chosen: str) -> None:
            self._selected_col = chosen
            self._render_selected_stats()

        ctk.CTkOptionMenu(
            sel_row,
            values=cols,
            variable=col_var,
            command=_on_select,
            width=260,
            height=36,
            font=self._theme.font(13, "normal"),
            fg_color=self._theme.color("bg_subtle"),
            button_color=self._theme.color("bg_hover"),
            button_hover_color=self._theme.color("bg_active_subtle"),
            text_color=self._theme.color("text_primary"),
            dropdown_fg_color=self._theme.color("bg_surface"),
            dropdown_hover_color=self._theme.color("bg_hover"),
            dropdown_text_color=self._theme.color("text_primary"),
        ).pack(side="left")

        ctk.CTkLabel(
            sel_row,
            text=f"{format_int(summary.total_rows)} total records  •  {format_int(summary.total_columns)} columns",
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_muted"),
        ).pack(side="right")

        # Selected column statistic cards container
        self._stats_container = ctk.CTkFrame(self, fg_color="transparent")
        self._stats_container.pack(fill="x", padx=pad_x, pady=(0, 18))
        self._render_selected_stats()

        # All Columns Overview card
        overview = Card(self, self._theme, subtle=False, corner_radius=10)
        overview.pack(fill="x", padx=pad_x, pady=(0, 24))

        ctk.CTkLabel(
            overview,
            text="All Columns Overview  (click a column to view its statistics)",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=18, pady=(14, 10))

        # Header row (shared uniform grid weights ensure exact vertical alignment)
        col_weights = (3, 2, 2, 2, 2)
        tbl_hdr = ctk.CTkFrame(overview, fg_color=self._theme.color("bg_subtle"), corner_radius=6)
        tbl_hdr.pack(fill="x", padx=14, pady=(0, 4))
        for i, (w, lbl) in enumerate(zip(col_weights, ("Column", "Type", "Filled", "Missing", "Unique"))):
            tbl_hdr.grid_columnconfigure(i, weight=w, uniform="stat_overview")
            ctk.CTkLabel(
                tbl_hdr,
                text=lbl,
                width=10,
                font=self._theme.font(12, "bold"),
                text_color=self._theme.color("text_primary"),
                anchor="w",
            ).grid(row=0, column=i, sticky="ew", padx=10, pady=8)

        for idx, info in enumerate(summary.column_infos):
            filled = summary.total_rows - info.missing_count
            row = ctk.CTkFrame(
                overview,
                fg_color=self._theme.color("bg_subtle") if idx % 2 == 1 else "transparent",
                corner_radius=6,
            )
            row.pack(fill="x", padx=14, pady=1)
            for i, w in enumerate(col_weights):
                row.grid_columnconfigure(i, weight=w, uniform="stat_overview")

            btn = ctk.CTkButton(
                row,
                text=truncate_text(info.name, 30),
                width=10,
                anchor="w",
                fg_color="transparent",
                hover_color=self._theme.color("bg_hover"),
                text_color=self._theme.color("text_primary"),
                font=self._theme.font(12, "bold"),
                height=30,
                command=lambda c=info.name, v=col_var: self._select_column(c, v),
            )
            btn.grid(row=0, column=0, sticky="ew", padx=(4, 10), pady=3)

            vals = [
                info.effective_type,
                format_int(filled),
                format_int(info.missing_count),
                format_int(info.unique_count),
            ]
            for col_i, val_text in enumerate(vals, start=1):
                ctk.CTkLabel(
                    row,
                    text=val_text,
                    width=10,
                    font=self._theme.font(12, "normal"),
                    text_color=self._theme.color("text_secondary"),
                    anchor="w",
                ).grid(row=0, column=col_i, sticky="ew", padx=10, pady=6)

        ctk.CTkFrame(overview, height=10, fg_color="transparent").pack()

    def _select_column(self, col_name: str, col_var: tk.StringVar) -> None:
        self._selected_col = col_name
        col_var.set(col_name)
        self._render_selected_stats()

    def _render_selected_stats(self) -> None:
        if self._stats_container is None or self._app.current_df is None or self._app.dataset_summary is None:
            return
        for child in self._stats_container.winfo_children():
            child.destroy()

        col = self._selected_col
        if not col or col not in self._app.current_df.columns:
            return

        type_map = get_column_type_map(self._app.dataset_summary)
        col_type = type_map.get(col, "Text")
        stats = compute_column_statistics(self._app.current_df, col, col_type)

        # Header badge line
        top = ctk.CTkFrame(self._stats_container, fg_color="transparent")
        top.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            top,
            text=f"{stats.column}",
            font=self._theme.font(17, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            top,
            text=stats.column_type,
            font=self._theme.font(11, "bold"),
            fg_color=self._theme.color("badge_dark_bg"),
            text_color=self._theme.color("badge_dark_fg"),
            corner_radius=6,
            padx=10,
            pady=3,
        ).pack(side="left")

        # Metric cards grid (3 columns per row)
        cards_grid = ctk.CTkFrame(self._stats_container, fg_color="transparent")
        cards_grid.pack(fill="x", pady=(0, 12))
        cols_per_row = 3
        for c_idx in range(cols_per_row):
            cards_grid.grid_columnconfigure(c_idx, weight=1, uniform="stat_cards")

        for idx, (label, val_str) in enumerate(stats.metrics):
            r = idx // cols_per_row
            c = idx % cols_per_row
            pad_l = 0 if c == 0 else 6
            pad_r = 0 if c == cols_per_row - 1 else 6
            StatTile(cards_grid, self._theme, label=label, value=val_str).grid(
                row=r,
                column=c,
                sticky="nsew",
                padx=(pad_l, pad_r),
                pady=(0, 10),
            )

        # For Text columns, display Top Most Frequent Values cleanly
        if stats.top_values:
            freq_card = Card(self._stats_container, self._theme, subtle=False, corner_radius=10)
            freq_card.pack(fill="x", pady=(2, 0))

            ctk.CTkLabel(
                freq_card,
                text="Most Frequent Values",
                font=self._theme.font(14, "bold"),
                text_color=self._theme.color("text_primary"),
            ).pack(anchor="w", padx=18, pady=(14, 10))

            for idx, (val_label, cnt, pct) in enumerate(stats.top_values):
                row = ctk.CTkFrame(
                    freq_card,
                    fg_color=self._theme.color("bg_subtle") if idx % 2 == 0 else "transparent",
                    corner_radius=6,
                )
                row.pack(fill="x", padx=14, pady=2)

                ctk.CTkLabel(
                    row,
                    text=truncate_text(val_label, 48),
                    font=self._theme.font(13, "bold" if idx == 0 else "normal"),
                    text_color=self._theme.color("text_primary"),
                    anchor="w",
                ).pack(side="left", padx=10, pady=8)

                ctk.CTkLabel(
                    row,
                    text=f"{format_int(cnt)}  ({pct:.1f}%)",
                    font=self._theme.font(12, "normal"),
                    text_color=self._theme.color("text_secondary"),
                ).pack(side="right", padx=10, pady=8)

            ctk.CTkFrame(freq_card, height=10, fg_color="transparent").pack()
