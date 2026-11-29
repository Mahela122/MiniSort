"""Main application window shell for MiniSort — navigation, workspace toolbar, state, and background workers."""

from __future__ import annotations

from pathlib import Path
import queue
import threading
import time
import tkinter as tk
from typing import Any, Callable

import customtkinter as ctk
import pandas as pd

from core.data_detector import analyze_dataset, coerce_dataframe_types
from core.export_manager import export_dataset
from core.file_handler import get_excel_sheet_names, load_spreadsheet
from core.history_manager import HistoryManager
from core.models import DatasetSummary, LoadedDataset
from ui.about_page import AboutPage
from ui.cleaning_page import CleaningPage
from ui.components import (
    GhostButton,
    LoadingOverlay,
    PrimaryButton,
    SecondaryButton,
    show_alert_dialog,
    show_confirm_dialog,
)
from ui.dashboard import DashboardPage
from ui.dialogs import (
    show_column_type_inspector_dialog,
    show_export_dialog,
    show_export_success_dialog,
    show_history_dialog,
    show_sheet_selector_dialog,
    show_welcome_guide_dialog,
)
from ui.splash import SplashScreen
from ui.filtering_page import FilteringPage
from ui.preview_page import PreviewPage
from ui.recent_files_page import RecentFilesPage
from ui.settings_page import SettingsPage
from ui.sidebar import Sidebar
from ui.sorting_page import SortingPage
from ui.statistics_page import StatisticsPage
from ui.theme import ThemeManager
from ui.upload_page import parse_dropped_file_path, prompt_open_spreadsheet
from utils.config_manager import ConfigManager
from utils.constants import (
    APP_NAME,
    APP_VERSION,
    APP_WINDOW_TITLE,
    DEFAULT_WINDOW_HEIGHT,
    DEFAULT_WINDOW_WIDTH,
    LARGE_DATASET_WARNING_ROWS,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
)
from utils.helpers import format_int, get_asset_path, truncate_text
from utils.logger import get_logger
from utils.validators import MiniSortError, translate_exception, validate_import_file

logger = get_logger("main_window")

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    _HAS_DND = True

    class _RootBase(ctk.CTk, TkinterDnD.DnDWrapper):
        pass

except Exception:
    _HAS_DND = False
    DND_FILES = None  # type: ignore[assignment]

    class _RootBase(ctk.CTk):  # type: ignore[no-redef]
        pass


class MainWindow(_RootBase):
    """Top-level desktop window for MiniSort."""

    def __init__(
        self,
        config: ConfigManager | None = None,
        show_splash: bool = False,
        show_welcome: bool = False,
        splash_duration_sec: float = 3.0,
        initial_file: str | None = None,
    ) -> None:
        self.config = config or ConfigManager()
        self.theme = ThemeManager(
            variant=str(self.config.get("theme_variant", "Standard Monochrome")),
            background_preset=str(self.config.get("background_preset", "Pure White")),
            custom_bg_color=str(self.config.get("custom_bg_color", "#FFFFFF")),
            text_size=str(self.config.get("text_size", "Normal")),
            table_density=str(self.config.get("table_density", "Comfortable")),
        )
        ThemeManager.apply_ctk_theme(is_dark=self.theme.is_dark)
        super().__init__()

        self._initial_file = initial_file
        splash: SplashScreen | None = None
        splash_start = time.perf_counter()
        if show_splash:
            self.withdraw()
            try:
                splash = SplashScreen(self, self.theme)
                splash.set_progress(0.10, "Loading MiniSort workspace...")
            except Exception:
                splash = None
                self.deiconify()

        if _HAS_DND:
            try:
                self.TkdndVersion = TkinterDnD._require(self)  # type: ignore[attr-defined]
            except Exception:
                logger.info("TkinterDnD unavailable on this runtime; drag-and-drop disabled cleanly.")

        self.history = HistoryManager()

        # Session & active dataset state
        self.dataset_summary: DatasetSummary | None = None
        self.source_file_path: str = ""
        self.source_file_name: str = ""
        self.source_file_type: str = ""
        self.active_sheet_name: str | None = None
        self.available_sheets: list[str] = []
        self.import_notices: list[str] = []
        self.files_processed_count: int = 0
        self.last_processed_file: str = ""

        self._active_page_key: str = "dashboard"
        self._is_busy: bool = False
        self._task_queue: queue.Queue[tuple[str, Any, Any]] = queue.Queue()
        self._pages: dict[str, ctk.CTkBaseClass] = {}

        self._configure_window()
        self._build_shell()
        self._bind_shortcuts()
        self._register_window_dnd()
        self.navigate("dashboard")

        if splash is not None:
            self._animate_splash(
                splash=splash,
                start_time=splash_start,
                duration_sec=max(0.5, float(splash_duration_sec)),
                show_welcome=show_welcome,
            )
        else:
            if show_welcome:
                self.after(180, lambda: self.open_welcome_guide(force=False))
            if self._initial_file:
                self.after(220, lambda p=self._initial_file: self.import_file_from_path(p))

    def _animate_splash(
        self,
        splash: SplashScreen,
        start_time: float,
        duration_sec: float,
        show_welcome: bool,
    ) -> None:
        if not self.winfo_exists():
            return
        elapsed = time.perf_counter() - start_time
        ratio = min(1.0, max(0.10, elapsed / duration_sec))

        if ratio < 0.35:
            status = "Loading MiniSort workspace..."
        elif ratio < 0.70:
            status = "Preparing spreadsheet tools..."
        elif ratio < 0.92:
            status = "Finalizing local engine..."
        else:
            status = "Ready!"

        splash.set_progress(ratio, status)
        if elapsed >= duration_sec:
            self.after(80, lambda s=splash, sw=show_welcome: self._reveal_after_splash(s, sw))
        else:
            self.after(
                40,
                lambda s=splash, st=start_time, dur=duration_sec, sw=show_welcome: self._animate_splash(
                    s, st, dur, sw
                ),
            )

    def _reveal_after_splash(self, splash: SplashScreen, show_welcome: bool) -> None:
        if not self.winfo_exists():
            return
        splash.close()
        self.deiconify()
        self.lift()
        self.focus_force()
        if self._initial_file:
            self.after(180, lambda p=self._initial_file: self.import_file_from_path(p))
        if show_welcome:
            self.after(220, lambda: self.open_welcome_guide(force=False))

    def open_welcome_guide(self, force: bool = False) -> None:
        """Show the Welcome, How to Use and What's New dialog on first run/upgrade or on demand."""
        last_seen = str(self.config.get("last_seen_version", "") or "")
        if not force and last_seen == APP_VERSION:
            return
        is_first_install = last_seen == ""

        def _on_dismiss(remember: bool) -> None:
            if remember:
                self.config.set("last_seen_version", APP_VERSION)

        show_welcome_guide_dialog(
            self,
            self.theme,
            is_first_install=is_first_install,
            on_dismiss=_on_dismiss,
        )

    # ------------------------------------------------------------------
    # Dataset convenience properties
    # ------------------------------------------------------------------
    def has_dataset(self) -> bool:
        return self.history.has_data and self.dataset_summary is not None

    @property
    def current_df(self) -> pd.DataFrame | None:
        return self.history.current_df

    @property
    def original_df(self) -> pd.DataFrame | None:
        return self.history.original_df

    def get_preview_page_size(self) -> int:
        try:
            return max(10, int(self.config.get("preview_page_size", 100)))
        except Exception:
            return 100

    # ------------------------------------------------------------------
    # Window setup & layout shell
    # ------------------------------------------------------------------
    def _configure_window(self) -> None:
        self.title(APP_WINDOW_TITLE)
        self.configure(fg_color=self.theme.color("bg_app"))
        self.minsize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        width = min(DEFAULT_WINDOW_WIDTH, max(MIN_WINDOW_WIDTH, screen_w - 80))
        height = min(DEFAULT_WINDOW_HEIGHT, max(MIN_WINDOW_HEIGHT, screen_h - 100))
        x = max(20, (screen_w - width) // 2)
        y = max(20, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

        ico_path = get_asset_path("images", "minisort.ico")
        if ico_path.exists():
            try:
                self.iconbitmap(str(ico_path))
            except Exception:
                pass

    def _build_shell(self) -> None:
        for child in self.winfo_children():
            child.destroy()

        self.configure(fg_color=self.theme.color("bg_app"))
        self.theme.configure_treeview_style()

        self._root_container = ctk.CTkFrame(self, fg_color=self.theme.color("bg_app"), corner_radius=0)
        self._root_container.pack(fill="both", expand=True)

        # Left Navigation Sidebar
        self._sidebar = Sidebar(self._root_container, self.theme, on_navigate=self.navigate)
        self._sidebar.pack(side="left", fill="y")

        # Right Workspace Area (Top Toolbar + Main Content Frame)
        self._workspace = ctk.CTkFrame(
            self._root_container,
            fg_color=self.theme.color("bg_app"),
            corner_radius=0,
        )
        self._workspace.pack(side="right", fill="both", expand=True)

        self._build_topbar()

        self._content_area = ctk.CTkFrame(
            self._workspace,
            fg_color=self.theme.color("bg_app"),
            corner_radius=0,
        )
        self._content_area.pack(fill="both", expand=True)

        # Create all views
        self._pages = {
            "dashboard": DashboardPage(self._content_area, self),
            "sort": SortingPage(self._content_area, self),
            "filter": FilteringPage(self._content_area, self),
            "clean": CleaningPage(self._content_area, self),
            "statistics": StatisticsPage(self._content_area, self),
            "recent": RecentFilesPage(self._content_area, self),
            "settings": SettingsPage(self._content_area, self),
            "about": AboutPage(self._content_area, self),
            "preview": PreviewPage(self._content_area, self),
        }

        self._loading_overlay = LoadingOverlay(self._workspace, self.theme)
        self._update_topbar()

    def _build_topbar(self) -> None:
        bar_wrap = ctk.CTkFrame(self._workspace, fg_color=self.theme.color("bg_surface"), corner_radius=0)
        bar_wrap.pack(fill="x")

        bar = ctk.CTkFrame(bar_wrap, fg_color="transparent", height=56)
        bar.pack(fill="x", padx=20)
        bar.pack_propagate(False)

        # Bottom border line
        ctk.CTkFrame(bar_wrap, height=1, fg_color=self.theme.color("border"), corner_radius=0).pack(fill="x")

        # Left: active file indicator pill
        left = ctk.CTkFrame(bar, fg_color="transparent")
        left.pack(side="left", fill="y")

        self._file_pill = ctk.CTkFrame(
            left,
            fg_color=self.theme.color("bg_subtle"),
            border_color=self.theme.color("border"),
            border_width=1,
            corner_radius=8,
        )
        self._file_pill.pack(side="left", pady=10)

        ctk.CTkLabel(
            self._file_pill,
            text="",
            image=self.theme.icon("file", "dark", 15),
        ).pack(side="left", padx=(10, 6), pady=6)

        self._file_status_lbl = ctk.CTkLabel(
            self._file_pill,
            text="No spreadsheet loaded",
            font=self.theme.font(12, "normal"),
            text_color=self.theme.color("text_secondary"),
        )
        self._file_status_lbl.pack(side="left", padx=(0, 12), pady=6)

        # Right: global quick workspace controls
        right = ctk.CTkFrame(bar, fg_color="transparent")
        right.pack(side="right", pady=10)

        self._btn_import = SecondaryButton(
            right,
            self.theme,
            text="Import",
            icon_name="upload",
            command=self.prompt_import_file,
            width=82,
            height=34,
        )
        self._btn_import.pack(side="left", padx=(0, 5))

        self._btn_preview = SecondaryButton(
            right,
            self.theme,
            text="Preview",
            icon_name="table",
            command=self.open_preview_page,
            width=86,
            height=34,
        )
        self._btn_preview.pack(side="left", padx=(0, 5))

        self._btn_compare = SecondaryButton(
            right,
            self.theme,
            text="Compare",
            icon_name="compare",
            command=self.open_compare_page,
            width=92,
            height=34,
        )
        self._btn_compare.pack(side="left", padx=(0, 5))

        self._btn_undo = SecondaryButton(
            right,
            self.theme,
            text="",
            icon_name="undo",
            command=self.undo_operation,
            width=38,
            height=34,
        )
        self._btn_undo.pack(side="left", padx=(0, 4))

        self._btn_redo = SecondaryButton(
            right,
            self.theme,
            text="",
            icon_name="redo",
            command=self.redo_operation,
            width=38,
            height=34,
        )
        self._btn_redo.pack(side="left", padx=(0, 4))

        self._btn_history = GhostButton(
            right,
            self.theme,
            text="History",
            command=self.open_history_dialog,
            width=58,
            height=34,
        )
        self._btn_history.pack(side="left", padx=(0, 5))

        self._btn_export = PrimaryButton(
            right,
            self.theme,
            text="Export",
            icon_name="export",
            command=self.open_export_dialog,
            width=88,
            height=34,
        )
        self._btn_export.pack(side="left")

    def _update_topbar(self) -> None:
        has_data = self.has_dataset()
        summary = self.dataset_summary

        if has_data and summary is not None:
            sheet_part = f" ({summary.sheet_name})" if summary.sheet_name else ""
            mod_tag = "  •  Modified" if self.history.is_modified else ""
            text = (
                f"{truncate_text(summary.file_name, 28)}{sheet_part}   •   "
                f"{format_int(summary.total_rows)} × {format_int(summary.total_columns)}{mod_tag}"
            )
            self._file_status_lbl.configure(
                text=text,
                font=self.theme.font(12, "bold"),
                text_color=self.theme.color("text_primary"),
            )
            self.title(f"{summary.file_name} — {APP_NAME}")
        else:
            self._file_status_lbl.configure(
                text="No spreadsheet loaded",
                font=self.theme.font(12, "normal"),
                text_color=self.theme.color("text_muted"),
            )
            self.title(APP_WINDOW_TITLE)

        state_data = "normal" if has_data else "disabled"
        self._btn_preview.configure(state=state_data)
        self._btn_compare.configure(state=state_data)
        self._btn_history.configure(state=state_data)
        self._btn_export.configure(state=state_data)
        self._btn_undo.configure(state="normal" if self.history.can_undo else "disabled")
        self._btn_redo.configure(state="normal" if self.history.can_redo else "disabled")

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-o>", lambda _e: self.prompt_import_file())
        self.bind("<Control-O>", lambda _e: self.prompt_import_file())
        self.bind("<Control-z>", lambda _e: self._shortcut_undo())
        self.bind("<Control-Z>", lambda _e: self._shortcut_undo())
        self.bind("<Control-y>", lambda _e: self._shortcut_redo())
        self.bind("<Control-Y>", lambda _e: self._shortcut_redo())
        self.bind("<Control-e>", lambda _e: self._shortcut_export())
        self.bind("<Control-E>", lambda _e: self._shortcut_export())

    def _shortcut_undo(self) -> None:
        # Avoid hijacking Undo when user is typing inside an Entry text box
        if isinstance(self.focus_get(), (tk.Entry, tk.Text)):
            return
        if self.history.can_undo and not self._is_busy:
            self.undo_operation()

    def _shortcut_redo(self) -> None:
        if isinstance(self.focus_get(), (tk.Entry, tk.Text)):
            return
        if self.history.can_redo and not self._is_busy:
            self.redo_operation()

    def _shortcut_export(self) -> None:
        if self.has_dataset() and not self._is_busy:
            self.open_export_dialog()

    def _register_window_dnd(self) -> None:
        if not _HAS_DND or DND_FILES is None:
            return
        try:
            self.drop_target_register(DND_FILES)  # type: ignore[attr-defined]
            self.dnd_bind("<<Drop>>", self._on_window_drop)  # type: ignore[attr-defined]
        except Exception:
            pass

    def _on_window_drop(self, event: Any) -> None:
        if self._is_busy:
            return
        path = parse_dropped_file_path(getattr(event, "data", ""))
        if path:
            self.import_file_from_path(path)

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------
    def navigate(self, key: str) -> None:
        if key not in self._pages:
            return
        self._active_page_key = key
        if key != "preview":
            self._sidebar.set_active(key)

        for page_key, page_widget in self._pages.items():
            if page_key == key:
                page_widget.pack(fill="both", expand=True)
                if hasattr(page_widget, "refresh"):
                    page_widget.refresh()  # type: ignore[attr-defined]
            else:
                page_widget.pack_forget()

    def open_preview_page(self) -> None:
        preview = self._pages.get("preview")
        if isinstance(preview, PreviewPage):
            preview.set_mode("Data Preview")
        self.navigate("preview")

    def open_compare_page(self) -> None:
        preview = self._pages.get("preview")
        if isinstance(preview, PreviewPage):
            preview.set_mode("Before & After")
        self.navigate("preview")

    def refresh_dashboard(self) -> None:
        dash = self._pages.get("dashboard")
        if dash is not None and hasattr(dash, "refresh"):
            dash.refresh()  # type: ignore[attr-defined]

    def refresh_all_pages(self) -> None:
        self._update_topbar()
        active_widget = self._pages.get(self._active_page_key)
        if active_widget is not None and hasattr(active_widget, "refresh"):
            active_widget.refresh()  # type: ignore[attr-defined]

    # ------------------------------------------------------------------
    # Background worker engine (keeps UI responsive on large files)
    # ------------------------------------------------------------------
    def run_in_background(
        self,
        title: str,
        detail: str,
        work_fn: Callable[[], Any],
        on_success: Callable[[Any], None],
        error_context: str = "processing your file",
    ) -> None:
        if self._is_busy:
            return
        self._is_busy = True
        self._loading_overlay.show(title=title, detail=detail)

        def _worker() -> None:
            try:
                result = work_fn()
            except Exception as exc:
                if not isinstance(exc, MiniSortError):
                    logger.exception("Technical error while %s", error_context)
                else:
                    logger.warning("User-facing error while %s: %s", error_context, exc.user_message)
                msg = translate_exception(exc, error_context)
                self._task_queue.put(("err", msg, None))
                return

            self._task_queue.put(("ok", result, on_success))

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        self.after(25, self._poll_task_queue)

    def _poll_task_queue(self) -> None:
        if not self.winfo_exists():
            return
        try:
            status, payload, callback = self._task_queue.get_nowait()
        except queue.Empty:
            if self._is_busy:
                self.after(25, self._poll_task_queue)
            return

        if status == "ok":
            self._finish_background_success(payload, callback)
        else:
            self._finish_background_error(str(payload))

    def _finish_background_success(self, result: Any, on_success: Callable[[Any], None]) -> None:
        if not self.winfo_exists():
            return
        self._is_busy = False
        self._loading_overlay.hide()
        try:
            on_success(result)
        except Exception as exc:
            logger.exception("Error in UI callback after background task")
            show_alert_dialog(
                self,
                self.theme,
                "Action Could Not Finish",
                translate_exception(exc, "updating the screen"),
            )

    def _finish_background_error(self, user_message: str) -> None:
        if not self.winfo_exists():
            return
        self._is_busy = False
        self._loading_overlay.hide()
        show_alert_dialog(self, self.theme, "Could Not Complete Action", user_message)

    # ------------------------------------------------------------------
    # File Import & Worksheet Selection
    # ------------------------------------------------------------------
    def prompt_import_file(self) -> None:
        if self._is_busy:
            return
        initial_dir = str(Path(self.source_file_path).parent) if self.source_file_path else None
        chosen = prompt_open_spreadsheet(initial_dir=initial_dir)
        if chosen:
            self.import_file_from_path(chosen)

    def import_file_from_path(self, file_path: str, sheet_name: str | None = None) -> None:
        if self._is_busy:
            return

        # Step 1: Fast pre-validation
        try:
            valid_path = validate_import_file(file_path)
        except Exception as exc:
            show_alert_dialog(
                self,
                self.theme,
                "Cannot Import File",
                translate_exception(exc, "checking the selected file"),
            )
            return

        # Step 2: Worksheet selection for multi-sheet Excel files
        chosen_sheet = sheet_name
        ext = valid_path.suffix.lower()
        if ext in (".xlsx", ".xls") and chosen_sheet is None:
            try:
                sheets = get_excel_sheet_names(valid_path)
            except Exception as exc:
                logger.warning("Failed to list worksheets for %s: %s", valid_path.name, type(exc).__name__)
                show_alert_dialog(
                    self,
                    self.theme,
                    "Cannot Open Excel File",
                    translate_exception(exc, "reading Excel worksheets"),
                )
                return

            if len(sheets) > 1:
                chosen_sheet = show_sheet_selector_dialog(
                    self,
                    self.theme,
                    file_name=valid_path.name,
                    sheet_names=sheets,
                )
                if chosen_sheet is None:
                    # User clicked Cancel on worksheet selection
                    return
            else:
                chosen_sheet = sheets[0]

        # Step 3: Load & auto-detect in background thread
        def _work() -> tuple[LoadedDataset, pd.DataFrame, DatasetSummary]:
            loaded = load_spreadsheet(valid_path, sheet_name=chosen_sheet)
            initial_summary = analyze_dataset(
                loaded.df,
                file_name=loaded.file_name,
                file_path=loaded.file_path,
                file_type=loaded.file_type,
                sheet_name=loaded.sheet_name,
                import_notices=loaded.notices,
            )
            typed_df = coerce_dataframe_types(loaded.df, initial_summary.column_infos)
            final_summary = analyze_dataset(
                typed_df,
                file_name=loaded.file_name,
                file_path=loaded.file_path,
                file_type=loaded.file_type,
                sheet_name=loaded.sheet_name,
                import_notices=loaded.notices,
            )
            return loaded, typed_df, final_summary

        def _done(payload: tuple[LoadedDataset, pd.DataFrame, DatasetSummary]) -> None:
            loaded, typed_df, summary = payload
            self.source_file_path = loaded.file_path
            self.source_file_name = loaded.file_name
            self.source_file_type = loaded.file_type
            self.active_sheet_name = loaded.sheet_name
            self.available_sheets = list(loaded.available_sheets)
            self.import_notices = list(loaded.notices)

            import_desc = f"Imported {loaded.file_name}" + (
                f" (Sheet: {loaded.sheet_name})" if loaded.sheet_name else ""
            )
            self.history.reset_with_original(typed_df, overrides={}, description=import_desc)
            self.dataset_summary = summary

            self.files_processed_count += 1
            self.last_processed_file = loaded.file_name
            self.config.add_recent_file(loaded.file_path, sheet_name=loaded.sheet_name)

            self._update_topbar()

            # Move off non-data pages (Recent / Settings / About) directly to Dashboard
            if self._active_page_key in ("recent", "settings", "about"):
                self.navigate("dashboard")
            else:
                self.refresh_all_pages()

            if summary.total_rows >= LARGE_DATASET_WARNING_ROWS:
                show_alert_dialog(
                    self,
                    self.theme,
                    "Large Dataset Loaded",
                    (
                        f"Loaded {format_int(summary.total_rows)} rows cleanly. "
                        f"MiniSort displays {format_int(self.get_preview_page_size())} rows per preview page "
                        "to stay fast while processing all rows completely."
                    ),
                )

        self.run_in_background(
            title=f"Importing {valid_path.name}...",
            detail="Reading records and automatically detecting column types.",
            work_fn=_work,
            on_success=_done,
            error_context="importing the spreadsheet",
        )

    def prompt_switch_worksheet(self) -> None:
        if not self.source_file_path or len(self.available_sheets) <= 1:
            return
        chosen = show_sheet_selector_dialog(
            self,
            self.theme,
            file_name=self.source_file_name,
            sheet_names=self.available_sheets,
        )
        if chosen and chosen != self.active_sheet_name:
            self.import_file_from_path(self.source_file_path, sheet_name=chosen)

    # ------------------------------------------------------------------
    # Dataset state commits, Column Type Overrides, Undo / Redo
    # ------------------------------------------------------------------
    def _recompute_summary(self) -> None:
        if self.current_df is None:
            self.dataset_summary = None
            return
        self.dataset_summary = analyze_dataset(
            self.current_df,
            file_name=self.source_file_name,
            file_path=self.source_file_path,
            file_type=self.source_file_type,
            sheet_name=self.active_sheet_name,
            existing_overrides=self.history.current_overrides,
            import_notices=self.import_notices,
        )

    def commit_dataset_change(
        self,
        new_df: pd.DataFrame,
        description: str,
        category: str,
        overrides: dict[str, str] | None = None,
    ) -> None:
        self.history.push(new_df, description=description, category=category, overrides=overrides)
        self._recompute_summary()
        self.refresh_all_pages()

    def open_column_type_inspector(self) -> None:
        if not self.has_dataset() or self.dataset_summary is None or self.current_df is None:
            return
        new_overrides = show_column_type_inspector_dialog(
            self,
            self.theme,
            column_infos=self.dataset_summary.column_infos,
        )
        if new_overrides is None:
            return

        temp_summary = analyze_dataset(
            self.current_df,
            file_name=self.source_file_name,
            file_path=self.source_file_path,
            file_type=self.source_file_type,
            sheet_name=self.active_sheet_name,
            existing_overrides=new_overrides,
            import_notices=self.import_notices,
        )
        updated_df = coerce_dataframe_types(self.current_df, temp_summary.column_infos)
        desc = (
            f"Updated {len(new_overrides)} column type override(s)"
            if new_overrides
            else "Reset column types to automatic detection"
        )
        self.commit_dataset_change(updated_df, description=desc, category="type", overrides=new_overrides)

    def undo_operation(self) -> None:
        if not self.history.can_undo:
            return
        self.history.undo()
        self._recompute_summary()
        self.refresh_all_pages()

    def redo_operation(self) -> None:
        if not self.history.can_redo:
            return
        self.history.redo()
        self._recompute_summary()
        self.refresh_all_pages()

    def restore_original_dataset(self) -> None:
        if not self.has_dataset() or not self.history.is_modified:
            return
        if not show_confirm_dialog(
            self,
            self.theme,
            title="Restore Original Dataset?",
            message=(
                "Revert all sorting, filtering and cleaning changes back to the originally imported dataset? "
                "(You can still Undo this step if needed.)"
            ),
            confirm_text="Restore Original",
        ):
            return
        self.history.restore_original()
        self._recompute_summary()
        self.refresh_all_pages()

    def open_history_dialog(self) -> None:
        if not self.has_dataset():
            return
        show_history_dialog(
            self,
            self.theme,
            operations=self.history.get_recent_operations(),
            can_undo=self.history.can_undo,
            can_redo=self.history.can_redo,
            on_undo=self.undo_operation,
            on_redo=self.redo_operation,
            on_restore_original=self.restore_original_dataset,
        )

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------
    def open_export_dialog(self) -> None:
        if not self.has_dataset() or self.current_df is None or self.original_df is None:
            return
        last_op = self.history.last_operation
        category = last_op.category if last_op else "import"
        default_fmt = str(self.config.get("default_export_format", "xlsx"))

        def _do_export(target_df: pd.DataFrame, dest_path: Path, fmt: str) -> None:
            sheet_title = self.active_sheet_name or "Data"

            def _work() -> Path:
                return export_dataset(target_df, dest_path, export_format=fmt, sheet_name=sheet_title)

            def _done(saved_path: Path) -> None:
                show_export_success_dialog(self, self.theme, saved_path=saved_path, row_count=len(target_df))

            self.run_in_background(
                title=f"Exporting {dest_path.name}...",
                detail=f"Writing {format_int(len(target_df))} rows safely to disk.",
                work_fn=_work,
                on_success=_done,
                error_context="exporting the file",
            )

        show_export_dialog(
            self,
            self.theme,
            source_file_path=self.source_file_path,
            source_file_name=self.source_file_name,
            current_df=self.current_df,
            original_df=self.original_df,
            operation_category=category,
            default_format=default_fmt,
            on_confirm_export=_do_export,
        )

    # ------------------------------------------------------------------
    # Settings update
    # ------------------------------------------------------------------
    def apply_settings_update(self, updates: dict[str, Any]) -> None:
        prev_visual = (
            self.theme.variant,
            self.theme.background_preset,
            self.theme.custom_bg_color,
            self.theme.text_size,
            self.theme.table_density,
        )
        self.config.update_settings(updates)
        self.theme.configure(
            variant=str(self.config.get("theme_variant", "Standard Monochrome")),
            background_preset=str(self.config.get("background_preset", "Pure White")),
            custom_bg_color=str(self.config.get("custom_bg_color", "#FFFFFF")),
            text_size=str(self.config.get("text_size", "Normal")),
            table_density=str(self.config.get("table_density", "Comfortable")),
        )
        new_visual = (
            self.theme.variant,
            self.theme.background_preset,
            self.theme.custom_bg_color,
            self.theme.text_size,
            self.theme.table_density,
        )
        if new_visual != prev_visual:
            self.theme.sync_ctk_appearance_mode()
            current_key = self._active_page_key
            self._build_shell()
            self.navigate(current_key)
        else:
            self.refresh_all_pages()
