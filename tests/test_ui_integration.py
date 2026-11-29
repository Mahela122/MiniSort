"""End-to-end UI journey and strict black-and-white compliance tests for MiniSort."""

from __future__ import annotations

from pathlib import Path
import re
import time

from core.export_manager import export_dataset
from ui.main_window import MainWindow
from utils.config_manager import ConfigManager
from utils.constants import APP_VERSION

HEX_RE = re.compile(r"^#([0-9a-fA-F]{6})$")


def _is_grayscale(val: object) -> bool:
    if not isinstance(val, str):
        return True
    v = val.strip()
    if v in ("", "transparent", "white", "black", "SystemButtonFace", "SystemWindow"):
        return True
    if v.lower().startswith(("gray", "grey")):
        return True
    m = HEX_RE.match(v)
    if not m:
        return True
    h = m.group(1)
    return int(h[0:2], 16) == int(h[2:4], 16) == int(h[4:6], 16)


def _wait_idle(app: MainWindow, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while app._is_busy and time.time() < deadline:
        app.update()
        time.sleep(0.02)
    app.update()


def test_full_user_journey_and_bw_theme(tmp_path: Path, multi_sheet_xlsx: Path) -> None:
    cfg = ConfigManager(tmp_path / "config.json")
    app = MainWindow(config=cfg)
    try:
        app.geometry("1000x650")
        app.update()

        # 1. Import multi-sheet Excel specifying worksheet
        app.import_file_from_path(str(multi_sheet_xlsx), sheet_name="Employees")
        _wait_idle(app)
        assert app.has_dataset()
        assert app.dataset_summary is not None
        assert app.dataset_summary.total_rows == 3
        assert app.files_processed_count == 1
        assert len(cfg.get_recent_files()) == 1

        # 2. Navigate to Sort Data & execute sort by Employee ID Ascending
        app.navigate("sort")
        app.update()
        sort_page = app._pages["sort"]
        sort_page._condition_specs = [{"column": "Employee ID", "ascending": True}]  # type: ignore[attr-defined]
        sort_page._run_sort()  # type: ignore[attr-defined]
        _wait_idle(app)

        assert app.current_df is not None
        assert app.current_df["Employee ID"].tolist() == [1, 2, 3]
        assert app.current_df["Employee Name"].tolist() == ["Alex", "Peter", "John"]

        # 3. Preview & Before/After Comparison
        app.open_preview_page()
        app.update()
        app.open_compare_page()
        app.update()

        # 4. Undo & Redo
        assert app.history.can_undo
        app.undo_operation()
        app.update()
        assert app.current_df["Employee ID"].tolist() == [2, 1, 3]
        assert app.history.can_redo
        app.redo_operation()
        app.update()
        assert app.current_df["Employee ID"].tolist() == [1, 2, 3]

        # 5. Export sorted dataset
        out_path = export_dataset(app.current_df, tmp_path / "sorted_out.xlsx")
        assert out_path.exists()

        # 6. Visit every remaining page & verify strict B&W compliance
        violations: list[tuple[str, str, str]] = []

        def check_bw(w, page):
            for attr in ("_fg_color", "_bg_color", "_hover_color", "_border_color", "_text_color", "_progress_color"):
                if hasattr(w, attr):
                    val = getattr(w, attr)
                    items = val if isinstance(val, (list, tuple)) else [val]
                    for item in items:
                        if not _is_grayscale(item):
                            violations.append((page, type(w).__name__, str(item)))
            for ch in w.winfo_children():
                check_bw(ch, page)

        check_bw(app._sidebar, "sidebar")
        for key in ("dashboard", "sort", "filter", "clean", "statistics", "recent", "about", "preview"):
            app.navigate(key)
            app.update()
            check_bw(app._pages[key], key)

        assert violations == [], f"Non-grayscale UI colors found: {violations}"

        # 7. Regression check (v1.0.1 - v1.2.0): All Columns Overview aligns pixel-for-pixel
        assert APP_VERSION == "1.2.0"
        app.geometry("1260x780")
        app.import_file_from_path("sample_data/Sales_Orders.xlsx", sheet_name="Orders")
        _wait_idle(app)
        app.navigate("statistics")
        app.update()

        stats_page = app._pages["statistics"]
        overview_cards = [
            w for w in stats_page.winfo_children()
            if hasattr(w, "winfo_children") and any(
                getattr(c, "cget", lambda *_: "")("text").startswith("All Columns Overview")
                for c in w.winfo_children()
                if type(c).__name__ == "CTkLabel"
            )
        ]
        assert len(overview_cards) == 1
        card = overview_cards[0]
        row_frames = [
            c for c in card.winfo_children()
            if type(c).__name__ == "CTkFrame" and len(c.winfo_children()) == 5
        ]
        assert len(row_frames) >= 7  # 1 header + 6 data rows for Sales_Orders.xlsx

        header_xs = [row_frames[0].winfo_children()[i].winfo_x() for i in range(1, 5)]
        for row_idx, rframe in enumerate(row_frames[1:], start=1):
            row_xs = [rframe.winfo_children()[i].winfo_x() for i in range(1, 5)]
            assert row_xs == header_xs, f"Row {row_idx} misaligned: {row_xs} != {header_xs}"

        # 8. Regression check (v1.0.2): Export dialog defaults to Sorted Records and shows Export File button cleanly
        app.import_file_from_path("sample_data/Student_Records.csv")
        _wait_idle(app)
        app.navigate("sort")
        app.update()
        app._pages["sort"]._condition_specs = [{"column": "Student ID", "ascending": True}]  # type: ignore[attr-defined]
        app._pages["sort"]._run_sort()  # type: ignore[attr-defined]
        _wait_idle(app)

        app.open_export_dialog()
        dlgs = [w for w in app.winfo_children() if type(w).__name__ == "BaseModalDialog"]
        assert len(dlgs) == 1
        exp_dlg = dlgs[0]
        exp_dlg.update()
        time.sleep(0.05)
        exp_dlg.update()
        try:
            dlg_h = exp_dlg.winfo_height()
            dlg_top = exp_dlg.winfo_rooty()

            found_scope = None
            found_filename = None
            export_btn = None
            cancel_btn = None

            def _scan(w) -> None:
                nonlocal found_scope, found_filename, export_btn, cancel_btn
                t = type(w).__name__
                if t == "CTkOptionMenu" and found_scope is None:
                    found_scope = w.get()
                elif t == "CTkEntry" and found_filename is None:
                    found_filename = w.get()
                elif t == "PrimaryButton" and w.cget("text") == "Export File":
                    export_btn = w
                elif t == "SecondaryButton" and w.cget("text") == "Cancel":
                    cancel_btn = w
                for ch in w.winfo_children():
                    _scan(ch)

            _scan(exp_dlg)
            assert found_scope == "Sorted Records (10 rows)", f"Unexpected default scope: {found_scope}"
            assert found_filename == "Student_Records_Sorted", f"Unexpected default filename: {found_filename}"
            assert export_btn is not None and cancel_btn is not None

            for btn in (export_btn, cancel_btn):
                rel_y = btn.winfo_rooty() - dlg_top
                btn_h = btn.winfo_height()
                assert btn_h >= 30, f"Button too small: {btn_h}"
                assert rel_y >= 0 and (rel_y + btn_h) <= dlg_h, (
                    f"Button clipped outside dialog: rel_y={rel_y}, btn_h={btn_h}, dlg_h={dlg_h}"
                )
        finally:
            exp_dlg.destroy()

        # 9. Regression check (v1.0.3): Single sort condition row stays compact (no 200px empty frame bloat)
        #    and zero bloated empty CTkFrames exist across any page
        app.navigate("sort")
        app.update()
        sp = app._pages["sort"]
        assert sp._conditions_box.winfo_children()[0].winfo_height() < 100  # type: ignore[attr-defined]
        sp._add_condition()  # type: ignore[attr-defined]
        app.update()
        sp._remove_condition(1)  # type: ignore[attr-defined]
        app.update()
        assert sp._conditions_box.winfo_children()[0].winfo_height() < 100  # type: ignore[attr-defined]

        bloated: list[tuple[str, int, int]] = []

        def _check_empty_frames(w, page: str) -> None:
            non_canvas = [c for c in w.winfo_children() if type(c).__name__ != "CTkCanvas"]
            if type(w).__name__ in ("CTkFrame", "Card") and len(non_canvas) == 0:
                if w.winfo_height() >= 100 and w.winfo_width() >= 100:
                    bloated.append((page, w.winfo_width(), w.winfo_height()))
            for ch in non_canvas:
                _check_empty_frames(ch, page)

        for key in ("dashboard", "sort", "filter", "clean", "statistics", "recent", "settings", "about"):
            app.navigate(key)
            app.update()
            _check_empty_frames(app._pages[key], key)

        assert bloated == [], f"Bloated empty CTkFrames found: {bloated}"

        # 10. Regression check (v1.0.4): Background color presets, custom colors, text size & table density
        app.navigate("settings")
        app.update()

        app.apply_settings_update({"background_preset": "Soft Grey"})
        app.update()
        assert app.theme.background_preset == "Soft Grey"
        assert app.theme.is_dark is False
        assert app.theme.color("bg_app") == "#EFEFEF"

        app.apply_settings_update({"background_preset": "Dark Charcoal"})
        app.update()
        assert app.theme.is_dark is True
        assert app.theme.color("bg_app") == "#1A1A1A"

        app.apply_settings_update(
            {
                "background_preset": "Custom",
                "custom_bg_color": "#EAF4F4",
                "text_size": "Large",
                "table_density": "Compact",
            }
        )
        app.update()
        assert app.theme.is_dark is False
        assert app.theme.color("bg_app") == "#EAF4F4"
        assert app.theme.text_size == "Large"
        assert app.theme.table_density == "Compact"

        app.apply_settings_update({"background_preset": "Custom", "custom_bg_color": "#1C252C"})
        app.update()
        assert app.theme.is_dark is True

        # Reset cleanly back to Pure White defaults
        app.config.reset_settings()
        app.apply_settings_update(app.config.get_all_settings())
        app.update()
        assert app.theme.background_preset == "Pure White"
        assert app.theme.is_dark is False
        assert app.theme.text_size == "Normal"
        assert app.theme.table_density == "Comfortable"

        # 11. Regression check (v1.2.0): No visible UI widget text contains ", and " and custom logo exists
        assert Path("assets/images/minisort.png").exists()
        assert Path("assets/images/minisort.ico").exists()
        oxford_hits: list[tuple[str, str]] = []

        def _check_text(w, page: str) -> None:
            if hasattr(w, "cget"):
                try:
                    txt = w.cget("text")
                    if isinstance(txt, str) and ", and " in txt:
                        oxford_hits.append((page, txt))
                except Exception:
                    pass
            for ch in w.winfo_children():
                _check_text(ch, page)

        for key in ("dashboard", "sort", "filter", "clean", "statistics", "recent", "settings", "about", "preview"):
            app.navigate(key)
            app.update()
            _check_text(app._pages[key], key)
        assert oxford_hits == [], f"Found ', and ' in UI labels: {oxford_hits}"

        # Verify sidebar footer shows clean "Version X.Y.Z" format
        sidebar_texts: list[str] = []

        def _collect_sidebar_text(w) -> None:
            if type(w).__name__ == "CTkLabel":
                sidebar_texts.append(str(w.cget("text")))
            for ch in w.winfo_children():
                _collect_sidebar_text(ch)

        _collect_sidebar_text(app._sidebar)
        assert f"Version {APP_VERSION}" in sidebar_texts

        # 12. Verify SplashScreen and First-Time Welcome Guide (How to Use & What's New)
        from ui.splash import SplashScreen

        splash = SplashScreen(app, app.theme)
        try:
            splash.set_progress(0.5, "Loading...")
            splash.set_progress(1.0, "Ready!")
            assert splash.winfo_width() > 200
        finally:
            splash.close()

        # Verify first-time welcome guide pops up when last_seen_version is empty,
        # renders both tabs cleanly, keeps Get Started visible, and saves last_seen_version
        assert cfg.get("last_seen_version", "") == ""
        welcome_err: list[BaseException] = []

        def _inspect_and_close_welcome() -> None:
            wdlg = None
            try:
                dlgs = [w for w in app.winfo_children() if type(w).__name__ == "BaseModalDialog"]
                assert len(dlgs) == 1
                wdlg = dlgs[0]
                wdlg.update()
                time.sleep(0.05)
                wdlg.update()
                dlg_h = wdlg.winfo_height()
                dlg_top = wdlg.winfo_rooty()

                get_started_btn = None
                whats_new_btn = None

                def _scan_w(w) -> None:
                    nonlocal get_started_btn, whats_new_btn
                    if hasattr(w, "cget"):
                        try:
                            txt = w.cget("text")
                            if isinstance(txt, str):
                                assert ", and " not in txt, f"Found ', and ' in Welcome Guide: {txt}"
                                if type(w).__name__ in ("PrimaryButton", "SecondaryButton", "CTkButton"):
                                    if txt == "Get Started":
                                        get_started_btn = w
                                    elif txt == "What's New":
                                        whats_new_btn = w
                        except AssertionError:
                            raise
                        except Exception:
                            pass
                    for ch in w.winfo_children():
                        _scan_w(ch)

                _scan_w(wdlg)
                assert get_started_btn is not None and whats_new_btn is not None

                # Switch to What's New tab and verify zero ', and ' there too
                whats_new_btn._command()
                wdlg.update()
                _scan_w(wdlg)

                rel_y = get_started_btn.winfo_rooty() - dlg_top
                btn_h = get_started_btn.winfo_height()
                assert btn_h >= 30 and (rel_y + btn_h) <= dlg_h, (
                    f"Get Started clipped: rel_y={rel_y}, btn_h={btn_h}, dlg_h={dlg_h}"
                )
                get_started_btn._command()
                wdlg = None
            except BaseException as exc:
                welcome_err.append(exc)
            finally:
                if wdlg is not None and wdlg.winfo_exists():
                    wdlg.destroy()

        app.after(350, _inspect_and_close_welcome)
        app.open_welcome_guide(force=False)
        if welcome_err:
            raise welcome_err[0]
        assert cfg.get("last_seen_version") == APP_VERSION
    finally:
        app.destroy()
