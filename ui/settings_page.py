"""Settings Page for MiniSort — appearance/background settings and beginner-friendly defaults."""

from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser
from typing import TYPE_CHECKING

import customtkinter as ctk

from ui.components import (
    Card,
    PrimaryButton,
    SecondaryButton,
    SectionHeader,
    SegmentedToggle,
    show_alert_dialog,
    show_confirm_dialog,
)
from utils.constants import BACKGROUND_PRESETS

if TYPE_CHECKING:
    from ui.main_window import MainWindow


class SettingsPage(ctk.CTkScrollableFrame):
    """Focused Settings page covering Appearance (background color, text size, row density) and Data Defaults."""

    def __init__(self, master: ctk.CTkBaseClass, app: MainWindow) -> None:
        super().__init__(master, fg_color=app.theme.color("bg_app"), corner_radius=0)
        self._app = app
        self._theme = app.theme

        self._theme_toggle: SegmentedToggle | None = None
        self._text_size_toggle: SegmentedToggle | None = None
        self._density_toggle: SegmentedToggle | None = None
        self._export_toggle: SegmentedToggle | None = None
        self._sort_toggle: SegmentedToggle | None = None
        self._missing_toggle: SegmentedToggle | None = None
        self._page_size_var = tk.StringVar(value="100")
        self._recent_limit_var = tk.StringVar(value="15")

        self._bg_preset: str = "Pure White"
        self._custom_bg_hex: str = "#FFFFFF"

        self.refresh()

    def refresh(self) -> None:
        for child in self.winfo_children():
            child.destroy()

        pad_x = 28
        cfg = self._app.config.get_all_settings()
        self._bg_preset = str(cfg.get("background_preset", "Pure White"))
        self._custom_bg_hex = str(cfg.get("custom_bg_color", "#FFFFFF"))

        header = SectionHeader(
            self,
            self._theme,
            title="Settings",
            subtitle="Customize MiniSort's background color, text size, table density and default data options.",
        )
        header.pack(fill="x", padx=pad_x, pady=(20, 16))

        # ------------------------------------------------------------------
        # Card 1: Appearance & Display (Basic visual settings)
        # ------------------------------------------------------------------
        appear = Card(self, self._theme, subtle=False, corner_radius=10)
        appear.pack(fill="x", padx=pad_x, pady=(0, 16))

        ctk.CTkLabel(
            appear,
            text="Appearance & Display",
            font=self._theme.font(15, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        ctk.CTkLabel(
            appear,
            text="Click any background color below to preview and apply it immediately.",
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
        ).pack(anchor="w", padx=20, pady=(0, 12))

        # Background color swatch picker grid (3 columns × 2 rows: 5 presets + Custom Color)
        swatch_grid = ctk.CTkFrame(appear, fg_color="transparent")
        swatch_grid.pack(fill="x", padx=20, pady=(0, 14))
        cols_per_row = 3
        for i in range(cols_per_row):
            swatch_grid.grid_columnconfigure(i, weight=1, uniform="bg_swatches")

        for idx, (preset_name, meta) in enumerate(BACKGROUND_PRESETS.items()):
            selected = self._bg_preset == preset_name
            swatch_hex = str(meta["swatch"])
            self._build_swatch_tile(
                swatch_grid,
                row_idx=idx // cols_per_row,
                col_idx=idx % cols_per_row,
                label=preset_name,
                swatch_hex=swatch_hex,
                selected=selected,
                command=lambda p=preset_name: self._select_background_preset(p),
            )

        # Custom background color picker tile
        custom_idx = len(BACKGROUND_PRESETS)
        custom_selected = self._bg_preset == "Custom"
        custom_label = f"Custom ({self._custom_bg_hex})" if custom_selected else "Custom Color..."
        self._build_swatch_tile(
            swatch_grid,
            row_idx=custom_idx // cols_per_row,
            col_idx=custom_idx % cols_per_row,
            label=custom_label,
            swatch_hex=self._custom_bg_hex,
            selected=custom_selected,
            command=self._choose_custom_background,
        )

        ctk.CTkFrame(appear, height=1, fg_color=self._theme.color("border")).pack(fill="x", padx=20)

        # Border Contrast
        self._theme_toggle = self._add_toggle_row(
            appear,
            title="Border Contrast",
            description="Choose clean standard borders or stronger high-contrast borders.",
            options=["Standard Monochrome", "High-Contrast Monochrome"],
            initial=str(cfg.get("theme_variant", "Standard Monochrome")),
            on_change=lambda val: self._quick_apply({"theme_variant": val}),
        )

        # Text Size
        self._text_size_toggle = self._add_toggle_row(
            appear,
            title="Text Size",
            description="Adjust interface and table text size across MiniSort.",
            options=["Small", "Normal", "Large"],
            initial=str(cfg.get("text_size", "Normal")),
            on_change=lambda val: self._quick_apply({"text_size": val}),
        )

        # Table Row Density
        self._density_toggle = self._add_toggle_row(
            appear,
            title="Table Row Density",
            description="Control row spacing in spreadsheet previews (Compact shows more rows at once).",
            options=["Compact", "Comfortable", "Spacious"],
            initial=str(cfg.get("table_density", "Comfortable")),
            on_change=lambda val: self._quick_apply({"table_density": val}),
            show_divider=False,
        )

        # ------------------------------------------------------------------
        # Card 2: Data, Sorting & Export Defaults
        # ------------------------------------------------------------------
        form = Card(self, self._theme, subtle=False, corner_radius=10)
        form.pack(fill="x", padx=pad_x, pady=(0, 24))

        ctk.CTkLabel(
            form,
            text="Data, Sorting & Export Defaults",
            font=self._theme.font(15, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        # Default Export Format
        fmt_init = "CSV (.csv)" if str(cfg.get("default_export_format", "xlsx")) == "csv" else "Excel (.xlsx)"
        self._export_toggle = self._add_toggle_row(
            form,
            title="Default Export Format",
            description="Pre-selected file format when exporting sorted, filtered, or cleaned datasets.",
            options=["Excel (.xlsx)", "CSV (.csv)"],
            initial=fmt_init,
        )

        # Default Sorting Order
        self._sort_toggle = self._add_toggle_row(
            form,
            title="Default Sorting Order",
            description="Default direction when adding new sort conditions.",
            options=["Ascending", "Descending"],
            initial=str(cfg.get("default_sort_order", "Ascending")),
        )

        # Default Missing-Value Position
        self._missing_toggle = self._add_toggle_row(
            form,
            title="Default Missing-Value Position",
            description="Where blank or empty cells are placed when sorting a column.",
            options=["At the end", "At the beginning"],
            initial=str(cfg.get("default_missing_position", "At the end")),
        )

        # Preview Page Size
        self._page_size_var.set(str(cfg.get("preview_page_size", 100)))
        self._add_dropdown_row(
            form,
            title="Preview Page Size",
            description="Number of rows shown per page in the spreadsheet preview table.",
            variable=self._page_size_var,
            values=["50", "100", "250", "500"],
        )

        # Recent Files History Management
        self._recent_limit_var.set(str(cfg.get("max_recent_files", 15)))
        self._add_dropdown_row(
            form,
            title="Recent Files History Limit",
            description="Maximum number of recently opened spreadsheets remembered locally.",
            variable=self._recent_limit_var,
            values=["5", "10", "15", "20"],
            extra_button=("Clear History Now", self._clear_recent_history),
        )

        # Save & Reset bar
        footer = ctk.CTkFrame(form, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(12, 18))

        PrimaryButton(
            footer,
            self._theme,
            text="Save Settings",
            icon_name="check",
            command=self._save_settings,
            width=150,
            height=38,
        ).pack(side="left")

        SecondaryButton(
            footer,
            self._theme,
            text="Reset to Defaults",
            command=self._reset_settings,
            height=38,
        ).pack(side="left", padx=(10, 0))

    def _build_swatch_tile(
        self,
        parent: ctk.CTkFrame,
        row_idx: int,
        col_idx: int,
        label: str,
        swatch_hex: str,
        selected: bool,
        command,
    ) -> None:
        tile = ctk.CTkFrame(
            parent,
            fg_color=self._theme.color("bg_subtle"),
            border_color=self._theme.color("border_dark") if selected else self._theme.color("border"),
            border_width=2 if selected else 1,
            corner_radius=8,
        )
        tile.grid(
            row=row_idx,
            column=col_idx,
            sticky="nsew",
            padx=(0 if col_idx == 0 else 8, 0),
            pady=(0 if row_idx == 0 else 8, 0),
        )

        # Swatch preview bar
        preview = ctk.CTkFrame(
            tile,
            height=32,
            fg_color=swatch_hex,
            border_color=self._theme.color("border_strong"),
            border_width=1,
            corner_radius=6,
        )
        preview.pack(fill="x", padx=10, pady=(10, 6))

        btn = ctk.CTkButton(
            tile,
            text=label,
            height=28,
            corner_radius=6,
            fg_color=self._theme.color("btn_primary_bg") if selected else "transparent",
            hover_color=self._theme.color("btn_primary_hover") if selected else self._theme.color("bg_hover"),
            text_color=self._theme.color("btn_primary_text") if selected else self._theme.color("text_primary"),
            font=self._theme.font(11, "bold" if selected else "normal"),
            command=command,
        )
        btn.pack(fill="x", padx=8, pady=(0, 8))

        # Clicking the color preview bar also triggers selection
        preview.bind("<Button-1>", lambda _e: command())

    def _select_background_preset(self, preset_name: str) -> None:
        self._bg_preset = preset_name
        self._app.apply_settings_update({"background_preset": preset_name})

    def _choose_custom_background(self) -> None:
        _rgb, hex_color = colorchooser.askcolor(
            color=self._custom_bg_hex,
            title="Choose Background Color — MiniSort",
            parent=self._app,
        )
        if not hex_color:
            return
        chosen = hex_color.upper()
        self._bg_preset = "Custom"
        self._custom_bg_hex = chosen
        self._app.apply_settings_update(
            {
                "background_preset": "Custom",
                "custom_bg_color": chosen,
            }
        )

    def _quick_apply(self, partial_updates: dict[str, object]) -> None:
        self._app.apply_settings_update(partial_updates)

    def _add_toggle_row(
        self,
        parent: Card,
        title: str,
        description: str,
        options: list[str],
        initial: str,
        on_change=None,
        show_divider: bool = True,
    ) -> SegmentedToggle:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=12)

        left = ctk.CTkFrame(row, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True, padx=(0, 16))

        ctk.CTkLabel(
            left,
            text=title,
            font=self._theme.font(13, "bold"),
            text_color=self._theme.color("text_primary"),
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            left,
            text=description,
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
            anchor="w",
            wraplength=440,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        toggle = SegmentedToggle(
            row,
            self._theme,
            options=options,
            initial=initial,
            command=on_change,
            height=34,
        )
        toggle.pack(side="right")

        if show_divider:
            ctk.CTkFrame(parent, height=1, fg_color=self._theme.color("border")).pack(fill="x", padx=20)
        return toggle

    def _add_dropdown_row(
        self,
        parent: Card,
        title: str,
        description: str,
        variable: tk.StringVar,
        values: list[str],
        extra_button: tuple[str, object] | None = None,
    ) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=12)

        left = ctk.CTkFrame(row, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True, padx=(0, 16))

        ctk.CTkLabel(
            left,
            text=title,
            font=self._theme.font(13, "bold"),
            text_color=self._theme.color("text_primary"),
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            left,
            text=description,
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_secondary"),
            anchor="w",
            wraplength=440,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        right = ctk.CTkFrame(row, fg_color="transparent")
        right.pack(side="right")

        if extra_button is not None:
            btn_lbl, btn_cmd = extra_button
            SecondaryButton(right, self._theme, text=btn_lbl, command=btn_cmd, height=34).pack(
                side="left", padx=(0, 8)
            )

        ctk.CTkOptionMenu(
            right,
            values=values,
            variable=variable,
            width=110,
            height=34,
            font=self._theme.font(12, "normal"),
            fg_color=self._theme.color("bg_subtle"),
            button_color=self._theme.color("bg_hover"),
            button_hover_color=self._theme.color("bg_active_subtle"),
            text_color=self._theme.color("text_primary"),
            dropdown_fg_color=self._theme.color("bg_surface"),
            dropdown_hover_color=self._theme.color("bg_hover"),
            dropdown_text_color=self._theme.color("text_primary"),
        ).pack(side="left")

        ctk.CTkFrame(parent, height=1, fg_color=self._theme.color("border")).pack(fill="x", padx=20)

    def _save_settings(self) -> None:
        assert (
            self._theme_toggle
            and self._text_size_toggle
            and self._density_toggle
            and self._export_toggle
            and self._sort_toggle
            and self._missing_toggle
        )

        updates = {
            "theme_variant": self._theme_toggle.get(),
            "background_preset": self._bg_preset,
            "custom_bg_color": self._custom_bg_hex,
            "text_size": self._text_size_toggle.get(),
            "table_density": self._density_toggle.get(),
            "default_export_format": "csv" if "CSV" in self._export_toggle.get() else "xlsx",
            "default_sort_order": self._sort_toggle.get(),
            "default_missing_position": self._missing_toggle.get(),
            "preview_page_size": int(self._page_size_var.get()),
            "max_recent_files": int(self._recent_limit_var.get()),
        }
        self._app.apply_settings_update(updates)
        show_alert_dialog(
            self._app,
            self._theme,
            "Settings Saved",
            "Your MiniSort preferences have been saved locally and applied.",
        )

    def _reset_settings(self) -> None:
        if not show_confirm_dialog(
            self._app,
            self._theme,
            title="Reset Settings?",
            message="Reset all MiniSort settings (including background color and text size) back to their defaults? Your recent files list will be kept.",
            confirm_text="Reset Defaults",
        ):
            return
        self._app.config.reset_settings()
        self._app.apply_settings_update(self._app.config.get_all_settings())
        show_alert_dialog(
            self._app,
            self._theme,
            "Settings Reset",
            "All settings have been restored to their default values.",
        )

    def _clear_recent_history(self) -> None:
        if not show_confirm_dialog(
            self._app,
            self._theme,
            title="Clear Recent Files History?",
            message="Remove all saved entries from Recent Files? No files on your computer will be deleted.",
            confirm_text="Clear History",
        ):
            return
        self._app.config.clear_recent_files()
        self._app.refresh_all_pages()
        show_alert_dialog(
            self._app,
            self._theme,
            "History Cleared",
            "Recent files history has been cleared.",
        )
