"""About Page for MiniSort displaying application info, version, technologies, and offline privacy details."""

from __future__ import annotations

from typing import TYPE_CHECKING

import customtkinter as ctk

from ui.components import Card, SecondaryButton, SectionHeader
from utils.constants import (
    APP_DESCRIPTION,
    APP_DEVELOPER,
    APP_GITHUB_URL,
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
)
from utils.helpers import open_in_file_explorer
from utils.logger import get_log_file_path

if TYPE_CHECKING:
    from ui.main_window import MainWindow


class AboutPage(ctk.CTkScrollableFrame):
    """Clean, minimalist About page explaining MiniSort and its offline design."""

    def __init__(self, master: ctk.CTkBaseClass, app: MainWindow) -> None:
        super().__init__(master, fg_color=app.theme.color("bg_app"), corner_radius=0)
        self._app = app
        self._theme = app.theme
        self.refresh()

    def refresh(self) -> None:
        for child in self.winfo_children():
            child.destroy()

        pad_x = 28

        header = SectionHeader(
            self,
            self._theme,
            title=f"About {APP_NAME}",
            subtitle="Application details, local privacy commitment and core technologies.",
        )
        header.pack(fill="x", padx=pad_x, pady=(20, 16))

        SecondaryButton(
            header.actions_frame,
            self._theme,
            text="Welcome & Quick Guide",
            icon_name="about",
            command=lambda: self._app.open_welcome_guide(force=True),
            height=34,
        ).pack(side="right")

        # Hero App Identity Card
        hero = Card(self, self._theme, subtle=False, corner_radius=12)
        hero.pack(fill="x", padx=pad_x, pady=(0, 14))

        hero_top = ctk.CTkFrame(hero, fg_color="transparent")
        hero_top.pack(fill="x", padx=22, pady=(20, 12))

        logo = self._theme.app_logo(56)
        if logo is not None:
            ctk.CTkLabel(hero_top, text="", image=logo).pack(side="left", padx=(0, 14))

        title_col = ctk.CTkFrame(hero_top, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            title_col,
            text=f"{APP_NAME}  —  {APP_TAGLINE}",
            font=self._theme.font(20, "bold"),
            text_color=self._theme.color("text_primary"),
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text=f"Version {APP_VERSION}   •   Windows Desktop Application   •   100% Offline",
            font=self._theme.font(12, "normal"),
            text_color=self._theme.color("text_muted"),
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkLabel(
            hero,
            text=APP_DESCRIPTION,
            font=self._theme.font(13, "normal"),
            text_color=self._theme.color("text_secondary"),
            wraplength=760,
            justify="left",
            anchor="w",
        ).pack(anchor="w", padx=22, pady=(0, 18))

        # Info & Privacy Grid
        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="x", padx=pad_x, pady=(0, 14))
        grid.grid_columnconfigure(0, weight=1, uniform="about_grid")
        grid.grid_columnconfigure(1, weight=1, uniform="about_grid")

        # Application Information Card
        info_card = Card(grid, self._theme, subtle=False, corner_radius=10)
        info_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(
            info_card,
            text="Application Information",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=18, pady=(16, 10))

        meta_rows = [
            ("Application Name", APP_NAME),
            ("Version", APP_VERSION),
            ("Publisher", APP_DEVELOPER),
            ("GitHub", APP_GITHUB_URL.replace("https://", "")),
            ("Platform", "Microsoft Windows (Desktop)"),
            ("Supported Formats", "CSV (.csv), Excel (.xlsx, .xls)"),
        ]
        for lbl, val in meta_rows:
            r = ctk.CTkFrame(info_card, fg_color="transparent")
            r.pack(fill="x", padx=18, pady=4)
            ctk.CTkLabel(
                r,
                text=lbl,
                font=self._theme.font(12, "bold"),
                text_color=self._theme.color("text_secondary"),
                width=140,
                anchor="w",
            ).pack(side="left")
            ctk.CTkLabel(
                r,
                text=val,
                font=self._theme.font(12, "normal"),
                text_color=self._theme.color("text_primary"),
                anchor="w",
            ).pack(side="left")

        ctk.CTkFrame(info_card, height=12, fg_color="transparent").pack()

        # Offline & Privacy Card
        priv_card = Card(grid, self._theme, subtle=True, corner_radius=10)
        priv_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        ctk.CTkLabel(
            priv_card,
            text="Offline & Privacy Guarantee",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=18, pady=(16, 10))

        points = [
            "Works completely offline — no internet connection required.",
            "No user accounts, registration, cloud storage, or analytics.",
            "All sorting, filtering, cleaning and exporting runs locally.",
            "Original source spreadsheets are never overwritten without permission.",
            "Diagnostic logs never record your spreadsheet cell values.",
        ]
        for pt in points:
            ctk.CTkLabel(
                priv_card,
                text=f"•  {pt}",
                font=self._theme.font(12, "normal"),
                text_color=self._theme.color("text_secondary"),
                wraplength=360,
                justify="left",
                anchor="w",
            ).pack(anchor="w", padx=18, pady=3)

        ctk.CTkFrame(priv_card, height=12, fg_color="transparent").pack()

        # Technologies Used Card
        tech_card = Card(self, self._theme, subtle=False, corner_radius=10)
        tech_card.pack(fill="x", padx=pad_x, pady=(0, 14))

        ctk.CTkLabel(
            tech_card,
            text="Technologies Used",
            font=self._theme.font(14, "bold"),
            text_color=self._theme.color("text_primary"),
        ).pack(anchor="w", padx=18, pady=(16, 10))

        tech_grid = ctk.CTkFrame(tech_card, fg_color="transparent")
        tech_grid.pack(fill="x", padx=18, pady=(0, 16))
        for c_i in range(4):
            tech_grid.grid_columnconfigure(c_i, weight=1, uniform="tech_pills")

        techs = [
            "Python 3",
            "CustomTkinter",
            "Pandas",
            "NumPy",
            "OpenPyXL",
            "Python CSV",
            "Pillow",
            "PyInstaller",
        ]
        for idx, tech in enumerate(techs):
            pill = ctk.CTkLabel(
                tech_grid,
                text=tech,
                font=self._theme.font(12, "bold"),
                fg_color=self._theme.color("bg_subtle"),
                text_color=self._theme.color("text_primary"),
                corner_radius=6,
                padx=12,
                pady=6,
            )
            pill.grid(
                row=idx // 4,
                column=idx % 4,
                sticky="ew",
                padx=(0 if idx % 4 == 0 else 8, 0),
                pady=4,
            )

        # Diagnostics footer card
        diag = Card(self, self._theme, subtle=True, corner_radius=10)
        diag.pack(fill="x", padx=pad_x, pady=(0, 24))

        drow = ctk.CTkFrame(diag, fg_color="transparent")
        drow.pack(fill="x", padx=18, pady=12)

        log_path = get_log_file_path()
        ctk.CTkLabel(
            drow,
            text=f"Local diagnostics log: {log_path}",
            font=self._theme.font(11, "normal"),
            text_color=self._theme.color("text_muted"),
            anchor="w",
        ).pack(side="left")

        SecondaryButton(
            drow,
            self._theme,
            text="Open Log Folder",
            icon_name="folder",
            command=lambda: open_in_file_explorer(log_path),
            height=30,
        ).pack(side="right")
