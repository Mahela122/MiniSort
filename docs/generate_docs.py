"""Generate MiniSort Project Documentation (.docx) and Project Q&A Guide (.pdf)."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Iterable

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = Path(__file__).resolve().parent
LOGO_PATH = PROJECT_ROOT / "assets" / "images" / "minisort.png"

APP_NAME = "MiniSort"
APP_TAGLINE = "Smart Spreadsheet Organizer for Windows"
APP_VERSION = "1.2.0"
APP_PUBLISHER = "Mahela122"
APP_GITHUB = "https://github.com/Mahela122"


# ======================================================================
# PART 1: Word Document (.docx) — Complete Project Documentation
# ======================================================================
def _set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top: int = 100, bottom: int = 100, left: int = 140, right: int = 140) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table, color: str = "D8D8D8") -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="333333"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:insideV w:val="none"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def _add_page_number_field(run) -> None:
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def _add_doc_heading(doc: Document, number: str, title: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    r_num = p.add_run(f"{number}  ")
    r_num.bold = True
    r_num.font.name = "Segoe UI"
    r_num.font.size = Pt(14)
    r_num.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    r_title = p.add_run(title)
    r_title.bold = True
    r_title.font.name = "Segoe UI"
    r_title.font.size = Pt(14)
    r_title.font.color.rgb = RGBColor(0x11, 0x11, 0x11)

    # Subtle bottom rule under section heading
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="4" w:color="DCDCDC"/></w:pBdr>'
    )
    p._p.get_or_add_pPr().append(pBdr)


def _add_doc_body(doc: Document, text: str, bold_prefix: str = "", space_after: int = 6) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.2
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.name = "Segoe UI"
        rb.font.size = Pt(10.5)
        rb.font.color.rgb = RGBColor(0x11, 0x11, 0x11)
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.font.size = Pt(10.5)
    r.font.color.rgb = RGBColor(0x33, 0x33, 0x33)


def _add_doc_bullets(doc: Document, items: Iterable[tuple[str, str]]) -> None:
    for lead, desc in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.18
        if lead:
            r1 = p.add_run(lead + ": ")
            r1.bold = True
            r1.font.name = "Segoe UI"
            r1.font.size = Pt(10)
            r1.font.color.rgb = RGBColor(0x11, 0x11, 0x11)
        r2 = p.add_run(desc)
        r2.font.name = "Segoe UI"
        r2.font.size = Pt(10)
        r2.font.color.rgb = RGBColor(0x33, 0x33, 0x33)


def _add_doc_callout(doc: Document, title: str, body: str) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    _set_cell_shading(cell, "F5F5F5")
    _set_cell_margins(cell, top=130, bottom=130, left=180, right=180)
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            '  <w:left w:val="single" w:sz="18" w:space="0" w:color="111111"/>'
            '  <w:top w:val="single" w:sz="4" w:space="0" w:color="E0E0E0"/>'
            '  <w:right w:val="single" w:sz="4" w:space="0" w:color="E0E0E0"/>'
            '  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="E0E0E0"/>'
            "</w:tcBorders>"
        )
    )
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    rt = p.add_run(title)
    rt.bold = True
    rt.font.name = "Segoe UI"
    rt.font.size = Pt(10.5)
    rt.font.color.rgb = RGBColor(0x11, 0x11, 0x11)

    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    p2.paragraph_format.line_spacing = 1.18
    rb = p2.add_run(body)
    rb.font.name = "Segoe UI"
    rb.font.size = Pt(10)
    rb.font.color.rgb = RGBColor(0x33, 0x33, 0x33)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def _add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths: list[float]) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl)

    # Header row
    hdr_row = tbl.rows[0]
    for idx, text in enumerate(headers):
        cell = hdr_row.cells[idx]
        cell.width = Inches(col_widths[idx])
        _set_cell_shading(cell, "111111")
        _set_cell_margins(cell, top=110, bottom=110, left=130, right=130)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(text)
        r.bold = True
        r.font.name = "Segoe UI"
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    # Data rows
    for r_idx, row_data in enumerate(rows):
        row = tbl.rows[r_idx + 1]
        bg = "FAFAFA" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.width = Inches(col_widths[c_idx])
            _set_cell_shading(cell, bg)
            _set_cell_margins(cell, top=90, bottom=90, left=130, right=130)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(val)
            r.bold = c_idx == 0
            r.font.name = "Segoe UI"
            r.font.size = Pt(9.5)
            r.font.color.rgb = RGBColor(0x11, 0x11, 0x11) if c_idx == 0 else RGBColor(0x33, 0x33, 0x33)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def build_project_docx(output_path: Path) -> Path:
    doc = Document()

    # Configure page margins & footer
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.85)
        section.right_margin = Inches(0.85)

        footer = section.footer
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r1 = fp.add_run(f"{APP_NAME} Version {APP_VERSION}  •  Publisher: {APP_PUBLISHER}  •  Page ")
        r1.font.name = "Segoe UI"
        r1.font.size = Pt(8.5)
        r1.font.color.rgb = RGBColor(0x77, 0x77, 0x77)
        r_pg = fp.add_run()
        r_pg.font.name = "Segoe UI"
        r_pg.font.size = Pt(8.5)
        r_pg.font.color.rgb = RGBColor(0x77, 0x77, 0x77)
        _add_page_number_field(r_pg)

    # Cover Header Banner Table (Logo + Title + Metadata)
    banner = doc.add_table(rows=1, cols=2)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    c_logo, c_title = banner.cell(0, 0), banner.cell(0, 1)
    c_logo.width = Inches(1.15)
    c_title.width = Inches(5.65)
    _set_cell_margins(c_logo, top=80, bottom=80, left=40, right=100)
    _set_cell_margins(c_title, top=80, bottom=80, left=60, right=40)

    if LOGO_PATH.exists():
        lp = c_logo.paragraphs[0]
        lp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        lp.add_run().add_picture(str(LOGO_PATH), width=Inches(0.95))

    tp = c_title.paragraphs[0]
    tp.paragraph_format.space_after = Pt(2)
    rt = tp.add_run(APP_NAME)
    rt.bold = True
    rt.font.name = "Segoe UI"
    rt.font.size = Pt(24)
    rt.font.color.rgb = RGBColor(0x11, 0x11, 0x11)

    tp2 = c_title.add_paragraph()
    tp2.paragraph_format.space_after = Pt(4)
    rs = tp2.add_run(f"{APP_TAGLINE} — Complete Project Documentation")
    rs.font.name = "Segoe UI"
    rs.font.size = Pt(12)
    rs.font.color.rgb = RGBColor(0x44, 0x44, 0x44)

    tp3 = c_title.add_paragraph()
    tp3.paragraph_format.space_after = Pt(0)
    rm = tp3.add_run(f"Version {APP_VERSION}   |   Publisher: {APP_PUBLISHER} (github.com/{APP_PUBLISHER})   |   Windows Desktop (100% Offline)")
    rm.font.name = "Segoe UI"
    rm.font.size = Pt(9)
    rm.font.color.rgb = RGBColor(0x73, 0x73, 0x73)

    # Divider line under header
    div = doc.add_paragraph()
    div.paragraph_format.space_before = Pt(4)
    div.paragraph_format.space_after = Pt(12)
    div._p.get_or_add_pPr().append(
        parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="1" w:color="111111"/></w:pBdr>')
    )

    # Section 1: Project Overview
    _add_doc_heading(doc, "01", "Executive Summary & Project Overview")
    _add_doc_body(
        doc,
        "MiniSort is a native, beginner-friendly Windows desktop application built to help ordinary users "
        "import, organize, sort, filter, clean and export CSV and Excel spreadsheets without needing "
        "technical expertise or Microsoft Excel formulas. Guided by the core design philosophy "
        "\"Make spreadsheet organization simple for everyone\", MiniSort turns multi-step spreadsheet "
        "tasks into clear, mistake-proof workflows.",
    )
    _add_doc_callout(
        doc,
        "100% Offline & Standalone Design",
        "MiniSort runs completely locally on Microsoft Windows. It requires no internet connection, "
        "no login or registration, no cloud storage and no external Python installation for end users. "
        "Original spreadsheet files are never overwritten without explicit user permission.",
    )
    _add_doc_bullets(
        doc,
        [
            ("Target Users", "Students, teachers, office staff, small business owners, data entry operators and beginners with little or no Excel experience."),
            ("Supported Formats", "Import .csv, .xlsx and .xls (Excel 97-2003); export clean formatted .xlsx workbooks and UTF-8 .csv files."),
            ("Primary User Journey", "Open MiniSort -> Import File -> Select Column -> Choose Sorting Order -> Sort Data -> Preview & Compare -> Export File."),
        ],
    )

    # Section 2: Core Features
    _add_doc_heading(doc, "02", "Complete Feature Set")
    _add_styled_table(
        doc,
        headers=["Module / Section", "Capabilities Delivered"],
        rows=[
            [
                "Startup Splash & Welcome Guide",
                "Smooth 3-second animated loading screen followed by a first-time / new-version Welcome dialog with 'How to Use' steps and 'What's New' release highlights.",
            ],
            [
                "Dashboard & File Import",
                "Welcoming dashboard with quick actions, session counters, drag-and-drop upload zone, multi-sheet Excel worksheet picker, automatic CSV encoding detection (UTF-8, UTF-8 BOM, UTF-16, CP1252, Latin-1) and delimiter sniffing.",
            ],
            [
                "Automatic Dataset Detection",
                "Detects row/column counts, missing values, duplicates and logical column types (Numeric, Text, Date, Empty). Protects postal codes, phone numbers and zero-padded IDs from losing leading zeros, with one-click manual type overrides.",
            ],
            [
                "Paginated Data Preview",
                "Fast monochrome spreadsheet table with row numbering, clear missing-value markers ('—'), horizontal/vertical scrolling and configurable page size (50-500 rows) while keeping the complete dataset intact.",
            ],
            [
                "Smart & Multi-Column Sorting",
                "Local rule-based Smart Sort Suggestions, complete-row preservation, proper numeric sorting (never sorted as strings), case-insensitive alphabetical sorting, chronological date sorting, missing-value positioning and multi-level sorting with level reordering.",
            ],
            [
                "Data Filtering",
                "Multi-condition filtering with Match All (AND) or Match Any (OR): Text (Contains, Does not contain, Equals, Starts with, Ends with), Numeric (Greater than, Less than, Equal to, Between) and Date (Before, After, Between). Non-destructive to original data.",
            ],
            [
                "Data Cleaning",
                "Six guided cleaning tools with confirmation dialogs and Undo: Remove Duplicates (all columns or selected subset), Remove Empty Rows, Remove Empty Columns, Replace Missing Values (empty text, custom value, numeric value, mean, median), Remove Extra Spaces (trim + normalize repeated spaces) and Text Formatting (UPPERCASE, lowercase, Title Case).",
            ],
            [
                "Data Statistics",
                "Clean statistic cards per column: Numeric (Count, Sum, Average, Minimum, Maximum, Median), Text (Total Values, Unique Values, Top 5 Most Frequent) and Date (Earliest, Latest, Date Range), plus an aligned All Columns Overview table.",
            ],
            [
                "Before/After Compare & Undo/Redo",
                "Side-by-side comparison of Original vs. Processed datasets with row/column deltas, operation history timeline, keyboard shortcuts (Ctrl+Z / Ctrl+Y), memory-capped Undo/Redo snapshots and Restore Original.",
            ],
            [
                "Safe Export System",
                "Export Sorted, Filtered, Cleaned or All Original records to formatted Excel (.xlsx with styled header, frozen header row and auto-fitted column widths) or UTF-8 CSV. Prevents accidental overwrite of source files and offers one-click 'Open Destination Folder'.",
            ],
            [
                "Recent Files & Settings",
                "Local JSON history (%APPDATA%\\MiniSort\\config.json) with missing-file detection. Appearance settings include 5 background presets (Pure White, Soft Grey, Warm Paper, Dark Charcoal, Pure Black), Custom Color picker with automatic contrast adaptation, Border Contrast, Text Size and Table Row Density.",
            ],
        ],
        col_widths=[1.85, 4.95],
    )

    # Section 3: Technology Stack
    _add_doc_heading(doc, "03", "Technology Stack")
    _add_styled_table(
        doc,
        headers=["Layer", "Technology", "Purpose in MiniSort"],
        rows=[
            ["Language", "Python 3.13", "Core application logic and native desktop runtime"],
            ["Desktop GUI", "CustomTkinter 6 + Tkinter/ttk", "Modern minimalist Windows UI, custom monochrome theme and fast Treeview table"],
            ["Drag & Drop", "tkinterdnd2", "Native Windows file drag-and-drop onto any screen"],
            ["Data Engine", "Pandas 3 + NumPy", "High-speed vectorized sorting, filtering, cleaning, statistics and type inference"],
            ["Excel / CSV I/O", "OpenPyXL, xlrd, Python csv", "Read/write .xlsx with styling, read legacy .xls and sniff/parse rugged .csv files"],
            ["Graphics", "Pillow (PIL)", "High-DPI Lucide-style monochrome icons and multi-resolution app icon (.png/.ico)"],
            ["Testing", "Pytest", "29 automated unit, performance, UI journey and layout regression tests"],
            ["Packaging", "PyInstaller + Inno Setup 6", "Standalone Windows executable (MiniSort.exe) and single-file installer (MiniSort_Setup.exe)"],
        ],
        col_widths=[1.25, 1.85, 3.70],
    )

    # Section 4: Software Architecture
    _add_doc_heading(doc, "04", "Modular Software Architecture")
    _add_doc_body(
        doc,
        "MiniSort strictly separates data-processing engines (core/) from desktop presentation components (ui/) "
        "and cross-cutting utilities (utils/). This layered design keeps every engine independently testable, "
        "prevents UI coupling and ensures maintainability.",
    )
    _add_styled_table(
        doc,
        headers=["Package / File", "Responsibility"],
        rows=[
            ["main.py", "Windows DPI awareness setup, logger initialization, 3-second SplashScreen launch and CLI file open handling."],
            ["core/file_handler.py", "Read-only CSV/XLSX/XLS importing, encoding & delimiter detection, worksheet inspection and header normalization."],
            ["core/data_detector.py", "Column type detection with leading-zero/phone/postal protection, safe coercion and vectorized empty-row detection."],
            ["core/sorting_engine.py", "Stable mergesort multi-column row sorting and local rule-based Smart Sort Suggestions."],
            ["core/filter_engine.py", "Typed text, numeric and date filter evaluation with AND/OR multi-filter composition."],
            ["core/cleaning_engine.py", "Non-mutating deduplication, blank row/column removal, missing-cell imputation, space trimming and text casing."],
            ["core/statistics_engine.py", "Column-level statistical aggregations for numeric, text, date and empty columns."],
            ["core/history_manager.py", "Memory-bounded Undo/Redo snapshot stack (150 MB / 20 steps) preserving the original baseline DataFrame."],
            ["core/export_manager.py", "Styled Excel (.xlsx) and UTF-8 CSV writing, descriptive filename suggestions and original-file overwrite guard."],
            ["ui/*.py", "Modular views (Dashboard, Sort, Filter, Clean, Statistics, Preview/Compare, Recent Files, Settings, About, Dialogs, Splash) + ThemeManager."],
            ["utils/*.py", "Constants, palette definitions, local JSON ConfigManager, beginner-friendly error translator and privacy-safe rotating file logger."],
            ["installer/MiniSort_Setup.iss", "Inno Setup 6 script compiling the PyInstaller bundle and sample spreadsheets into MiniSort_Setup.exe."],
        ],
        col_widths=[2.05, 4.75],
    )

    # Section 5: Performance, Privacy & Reliability
    _add_doc_heading(doc, "05", "Performance, Privacy & Data Safety")
    _add_doc_bullets(
        doc,
        [
            ("Non-Blocking UI Architecture", "All heavy file imports, sorts, filters, cleaning steps and exports execute on background worker threads synchronized through a thread-safe queue.Queue polled on the UI thread, preventing 'Not Responding' freezes."),
            ("Paginated Rendering", "Large datasets (tested up to 50,000+ rows) render only 50-500 rows per page in the preview widget while keeping 100% of rows active for processing and exporting."),
            ("Strict Data Protection", "Source spreadsheets are opened read-only. Exporting checks whether the destination matches the original path and asks for explicit confirmation before overwriting."),
            ("Privacy-Safe Diagnostics", "Technical errors are logged locally to %APPDATA%\\MiniSort\\logs\\minisort.log without ever writing spreadsheet cell values. Users only see clear, jargon-free error dialogs."),
            ("Adaptive Contrast Engine", "When users choose dark presets or any custom background color, perceived luminance is computed automatically to flip text, cards, borders and icon polarity for crisp readability."),
        ],
    )

    # Section 6: Testing & Windows Distribution
    _add_doc_heading(doc, "06", "Quality Assurance, Testing & Windows Packaging")
    _add_doc_body(
        doc,
        "Every core engine and end-to-end UI workflow is verified by an automated Pytest suite (29 tests, "
        "0 warnings) covering CSV/Excel importing, multi-sheet selection, leading-zero preservation, numeric/text/date/multi-column "
        "sorting, row integrity, missing values, filtering, all 6 cleaning operations, statistics, Undo/Redo, export round-trip "
        "fidelity, invalid/corrupted files, 50,000-row performance, pixel alignment, DPI-safe dialogs and appearance settings.",
    )
    _add_doc_callout(
        doc,
        "Zero-Python Standalone Distribution",
        "MiniSort is packaged with PyInstaller into dist\\MiniSort\\MiniSort.exe (embedding Python 3.13, Tcl/Tk, "
        "Pandas, NumPy, OpenPyXL, Pillow, tkinterdnd2 and Visual C++ runtime DLLs) and compiled with Inno Setup 6 into "
        "installer\\Output\\MiniSort_Setup.exe (~30.7 MB). Tested on a clean Python-free PATH as well as silent install, "
        "launch and uninstall verification.",
    )

    # Section 7: Quick User Guide
    _add_doc_heading(doc, "07", "Quick Start Guide for Users")
    _add_doc_bullets(
        doc,
        [
            ("Step 1 — Install", "Double-click MiniSort_Setup.exe, choose an installation folder (optional Desktop shortcut) and click Install. No Python or internet is needed."),
            ("Step 2 — Import", "Open MiniSort, wait for the 3-second loading screen, then drag and drop a .csv, .xlsx or .xls file or click Import File (Ctrl+O)."),
            ("Step 3 — Organize", "Use Sort Data (with Smart Suggestions or multi-column levels), Filter Data, Clean Data or Data Statistics."),
            ("Step 4 — Review & Export", "Check Before & After in Compare, use Undo/Redo (Ctrl+Z / Ctrl+Y) if needed, then click Export (Ctrl+E) to save your finished file."),
        ],
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return output_path


# ======================================================================
# PART 2: PDF Document (.pdf) — Project Q&A / Viva / Stakeholder Guide
# ======================================================================
QA_SECTIONS: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "Section A — Project Overview & Purpose",
        [
            (
                "Q1. What is MiniSort in one sentence?",
                "MiniSort is a 100% offline Windows desktop application that lets anyone import, sort, filter, clean, inspect and export CSV and Excel spreadsheets in a few clicks without needing Microsoft Excel skills or technical knowledge.",
            ),
            (
                "Q2. Why build MiniSort when Microsoft Excel and Google Sheets already exist?",
                "Excel is powerful but intimidating for beginners: users often accidentally sort a single column without expanding the selection (scrambling rows), lose leading zeros on postal codes or phone numbers, overwrite original files or struggle with multi-step menus. Google Sheets requires internet, an account and uploading private data to the cloud. MiniSort eliminates all of those risks with a focused, guided, offline-first workflow.",
            ),
            (
                "Q3. Who are the target users of MiniSort?",
                "Students, teachers, office employees, small business owners, data entry operators and everyday Windows users who regularly receive CSV or Excel lists (attendance sheets, sales orders, student marks, employee records, contact lists) and need to organize them quickly and safely.",
            ),
            (
                "Q4. Does MiniSort require an internet connection, account or subscription?",
                "No. MiniSort works 100% offline on the user's local Windows computer. There are no accounts, no sign-ups, no cloud servers, no external AI APIs and no tracking or analytics.",
            ),
        ],
    ),
    (
        "Section B — Core Features & How They Work",
        [
            (
                "Q5. How does MiniSort guarantee that sorting never scrambles rows?",
                "MiniSort never sorts an individual column in isolation. Instead, the sorting engine computes a single stable row index permutation (using mergesort) and reorders the entire DataFrame together via iloc[order]. Every value belonging to a record stays locked together across all columns.",
            ),
            (
                "Q6. How does MiniSort prevent numbers from being sorted alphabetically (like 1, 10, 2, 3)?",
                "During import, the automatic dataset detector identifies Numeric, Date, Text and Empty columns. When sorting a Numeric column, MiniSort builds a true numeric sort key (even handling commas or currency symbols like $50,000) so 1, 2, 3, 4, 5, 10 sort in exact numerical order. Dates are parsed chronologically rather than alphabetically.",
            ),
            (
                "Q7. Why don't postal codes, phone numbers or zero-padded IDs lose their leading zeros?",
                "Unlike spreadsheet tools that immediately convert '02108' into 2108, MiniSort reads raw CSV fields as strings first and runs identifier protection heuristics: columns matching identifier patterns (phone, postal, zip, code) or containing leading-zero values ('00123') are automatically kept as Text. Users can also inspect and override any column type manually.",
            ),
            (
                "Q8. How do Smart Sort Suggestions work without using any AI API?",
                "MiniSort uses a fast local rule-based scoring engine (core/sorting_engine.py) that analyzes column header names (such as Employee ID, Student Name, Department, Salary, Marks, Order Date) together with detected data types and uniqueness. It highlights the top 3-5 most helpful sorting columns locally in milliseconds.",
            ),
            (
                "Q9. How does multi-column sorting work?",
                "Users can add multiple sort levels (for example: Primary = Department Ascending, Secondary = Employee ID Ascending), reorder levels up or down and pick Ascending or Descending independently per level. The engine applies stable mergesort passes from least-significant to most-significant column, preventing duplicate columns and preserving tie order cleanly.",
            ),
            (
                "Q10. What data filtering and data cleaning operations are included?",
                "Filtering supports Text (Contains, Does not contain, Equals, Starts with, Ends with), Numeric (Greater than, Less than, Equal to, Between) and Date (Before, After, Between) with multi-filter AND/OR logic. Cleaning covers 6 tools: Remove Duplicate Rows (full row or chosen columns), Remove Empty Rows, Remove Empty Columns, Replace Missing Values (empty text, custom value, number, mean or median), Remove Extra Spaces (leading/trailing + repeated internal spaces) and Text Formatting (UPPERCASE, lowercase, Title Case).",
            ),
            (
                "Q11. How do Before & After Comparison and Undo/Redo protect users from mistakes?",
                "MiniSort keeps an immutable copy of the originally imported dataset alongside a HistoryManager stack. After any sort, filter or cleaning step, users can open Compare to view Original vs. Processed data side by side, press Ctrl+Z / Ctrl+Y to Undo or Redo or click Restore Original to revert cleanly.",
            ),
        ],
    ),
    (
        "Section C — Technical Architecture & Engineering Decisions",
        [
            (
                "Q12. Why was Python with CustomTkinter chosen instead of a web app or Electron?",
                "A native Python desktop application integrates directly with Pandas, NumPy and OpenPyXL without needing a local web server, browser runtime or heavy Chromium memory footprint. CustomTkinter delivers a clean modern Windows interface while keeping the compiled installer around 30.7 MB.",
            ),
            (
                "Q13. How is the codebase structured for maintainability?",
                "The project follows a clean separation of concerns: core/ contains pure UI-independent data engines (file_handler, data_detector, sorting_engine, filter_engine, cleaning_engine, statistics_engine, history_manager, export_manager), ui/ holds all views and reusable components and utils/ holds configuration, logging and validation helpers.",
            ),
            (
                "Q14. How does MiniSort keep the UI responsive when opening or sorting large files?",
                "Long-running file imports, sorts, filters, cleans and exports run on background daemon threads via MainWindow.run_in_background(). Worker threads never touch Tkinter widgets directly; instead they push results into a thread-safe queue.Queue polled on the main UI thread while displaying a non-blocking loading overlay.",
            ),
            (
                "Q15. How does the Data Preview handle large spreadsheets (e.g. 50,000+ rows)?",
                "MiniSort never loads unlimited rows into the UI widget simultaneously. DataTable uses a themed ttk.Treeview with configurable pagination (50, 100, 250 or 500 rows per page). Only the active page is rendered while all underlying rows remain complete in memory for sorting, filtering, cleaning and exporting.",
            ),
            (
                "Q16. How does Undo/Redo avoid running out of RAM on large datasets?",
                "HistoryManager enforces both a step limit (20 steps) and a memory budget (150 MB) by measuring each DataFrame's approximate memory footprint. If the undo stack exceeds the RAM budget, oldest intermediate snapshots are trimmed automatically while always retaining the latest undo step and the original dataset baseline.",
            ),
            (
                "Q17. How do custom background colors and Dark Mode stay readable everywhere?",
                "ThemeManager calculates perceived luminance (0.299R + 0.587G + 0.114B) for every preset or user-picked custom color. On dark backgrounds it automatically derives dark card/border shades, switches text to light contrast, activates CustomTkinter dark mode and flips monochrome icon polarity (dark <-> light) automatically.",
            ),
        ],
    ),
    (
        "Section D — Security, Privacy & Error Handling",
        [
            (
                "Q18. Can MiniSort accidentally corrupt or overwrite a user's original spreadsheet?",
                "No. Original files are opened read-only and never modified during import, sorting, filtering or cleaning. During export, MiniSort suggests a new descriptive filename (such as Employee_Data_Sorted.xlsx) and explicitly blocks overwriting the source file unless the user confirms a warning dialog.",
            ),
            (
                "Q19. What happens if a user selects a corrupted, empty, locked or unsupported file?",
                "MiniSort validates every file before reading and catches all parser, permission, encoding, memory and disk-space exceptions cleanly. Raw Python tracebacks are never shown to users; instead, validators.translate_exception converts technical errors into calm, actionable plain-English messages.",
            ),
            (
                "Q20. What information is stored locally by MiniSort?",
                "Only user preferences and recent file paths are saved locally in %APPDATA%\\MiniSort\\config.json and technical diagnostics are logged to %APPDATA%\\MiniSort\\logs\\minisort.log. MiniSort never writes spreadsheet cell values to log files and never stores hidden copies of user spreadsheets.",
            ),
        ],
    ),
    (
        "Section E — Testing, Packaging & Distribution",
        [
            (
                "Q21. Does someone need Python installed on their laptop to run MiniSort?",
                "No. MiniSort is packaged with PyInstaller into a self-contained Windows bundle (MiniSort.exe + embedded Python 3.13, Tcl/Tk, Pandas, NumPy, OpenPyXL, Pillow, tkinterdnd2 and Visual C++ runtime DLLs) and wrapped by Inno Setup into a single installer: MiniSort_Setup.exe (~30.7 MB). It has been verified running with Python completely removed from PATH.",
            ),
            (
                "Q22. What happens when a user installs MiniSort for the first time?",
                "Running MiniSort_Setup.exe lets the user pick an install directory and optional Desktop shortcut (no Admin rights required for per-user install). On first launch, MiniSort displays a smooth 3-second startup loading screen followed by a Welcome & Quick Guide explaining How to Use MiniSort and What's New.",
            ),
            (
                "Q23. How was MiniSort tested before release?",
                "An automated Pytest suite of 29 comprehensive tests verifies CSV encodings/delimiters, multi-sheet Excel import, auto column detection, leading-zero preservation, numeric/text/date/multi-column sorting, filtering, all 6 cleaning operations, statistics, Undo/Redo, export round-trip accuracy, 50,000-row performance, UI pixel alignment, DPI-safe dialogs, splash/welcome flows and appearance switching. Silent installation, launch and uninstallation of MiniSort_Setup.exe were also tested end to end.",
            ),
            (
                "Q24. Why might Windows Defender SmartScreen show a warning on another PC and what could be added in future versions?",
                "Because MiniSort_Setup.exe is an independent unsigned installer (without a paid EV code-signing certificate), Windows SmartScreen may show 'Windows protected your PC' on first download; users simply click 'More info -> Run anyway'. Future versions can add code signing, optional Polars acceleration for multi-million-row files, column splitting/merging, saved reusable sort/clean templates and basic chart visualizations.",
            ),
        ],
    ),
]


def _draw_pdf_chrome(canvas, doc) -> None:
    """Draw minimalist monochrome running header and footer on every page."""
    canvas.saveState()
    page_w, page_h = A4

    # Running top header on pages 2+
    if doc.page > 1:
        canvas.setStrokeColor(colors.HexColor("#DCDCDC"))
        canvas.setLineWidth(0.6)
        canvas.line(18 * mm, page_h - 16 * mm, page_w - 18 * mm, page_h - 16 * mm)
        canvas.setFont("Helvetica-Bold", 8.5)
        canvas.setFillColor(colors.HexColor("#111111"))
        canvas.drawString(18 * mm, page_h - 13.5 * mm, f"{APP_NAME}  —  Project Q&A Guide")
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(colors.HexColor("#737373"))
        canvas.drawRightString(page_w - 18 * mm, page_h - 13.5 * mm, f"Version {APP_VERSION}")

    # Bottom footer on all pages
    canvas.setStrokeColor(colors.HexColor("#DCDCDC"))
    canvas.setLineWidth(0.6)
    canvas.line(18 * mm, 16 * mm, page_w - 18 * mm, 16 * mm)
    canvas.setFont("Helvetica", 8.5)
    canvas.setFillColor(colors.HexColor("#737373"))
    canvas.drawString(18 * mm, 11 * mm, f"{APP_NAME} Version {APP_VERSION}  •  Publisher: {APP_PUBLISHER} (github.com/{APP_PUBLISHER})")
    canvas.drawRightString(page_w - 18 * mm, 11 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_qa_pdf(output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=21 * mm,
        bottomMargin=21 * mm,
        title=f"{APP_NAME} — Project Q&A Guide",
        author=APP_PUBLISHER,
        subject="Frequently Asked Questions, Architecture and Technical Q&A for MiniSort",
    )

    styles = getSampleStyleSheet()
    s_title = ParagraphStyle(
        "MSTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=25,
        textColor=colors.HexColor("#111111"),
    )
    s_subtitle = ParagraphStyle(
        "MSSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#4D4D4D"),
    )
    s_meta = ParagraphStyle(
        "MSMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#737373"),
    )
    s_intro = ParagraphStyle(
        "MSIntro",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.8,
        leading=14.5,
        textColor=colors.HexColor("#333333"),
    )
    s_sec = ParagraphStyle(
        "MSSec",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#FFFFFF"),
    )
    s_q = ParagraphStyle(
        "MSQ",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.8,
        leading=13.2,
        textColor=colors.HexColor("#111111"),
    )
    s_a = ParagraphStyle(
        "MSA",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.1,
        leading=13.0,
        textColor=colors.HexColor("#333333"),
    )

    story: list = []
    usable_w = A4[0] - 36 * mm

    # Cover Header Banner
    title_block = [
        Paragraph(html.escape(f"{APP_NAME} — Project Q&A Guide"), s_title),
        Spacer(1, 3),
        Paragraph("Answers to Common Technical, Product, Architecture and Viva Questions", s_subtitle),
        Spacer(1, 4),
        Paragraph(
            html.escape(
                f"Version {APP_VERSION}   •   Publisher: {APP_PUBLISHER} (github.com/{APP_PUBLISHER})   •   Windows Desktop (100% Offline)"
            ),
            s_meta,
        ),
    ]
    if LOGO_PATH.exists():
        logo = RLImage(str(LOGO_PATH), width=20 * mm, height=20 * mm)
        hdr_tbl = Table([[logo, title_block]], colWidths=[24 * mm, usable_w - 24 * mm])
        hdr_tbl.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(hdr_tbl)
    else:
        story.extend(title_block)

    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=1.4, color=colors.HexColor("#111111"), spaceAfter=10))

    # Quick intro box
    intro_box = Table(
        [
            [
                Paragraph(
                    "<b>How to use this guide:</b> This document provides clear, ready-to-use answers for "
                    "presentations, academic vivas, client demos, interviews or user questions about "
                    "<b>MiniSort</b> — covering its purpose, features, Python/CustomTkinter architecture, "
                    "offline privacy, testing and zero-Python Windows installation.",
                    s_intro,
                )
            ]
        ],
        colWidths=[usable_w],
    )
    intro_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F5F5F5")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#DCDCDC")),
                ("LINEBEFORE", (0, 0), (0, -1), 3.0, colors.HexColor("#111111")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(intro_box)
    story.append(Spacer(1, 10))

    # Sections & Q&A cards
    for sec_title, qa_list in QA_SECTIONS:
        sec_bar = Table([[Paragraph(html.escape(sec_title), s_sec)]], colWidths=[usable_w])
        sec_bar.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#111111")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )

        # Keep section banner glued to its first Q&A card so no orphaned section headers occur
        for idx, (question, answer) in enumerate(qa_list):
            qa_card = Table(
                [
                    [Paragraph(html.escape(question), s_q)],
                    [Paragraph(html.escape(answer), s_a)],
                ],
                colWidths=[usable_w],
            )
            qa_card.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#F7F7F7")),
                        ("BACKGROUND", (0, 1), (0, 1), colors.HexColor("#FFFFFF")),
                        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCDCDC")),
                        ("LINEBELOW", (0, 0), (0, 0), 0.4, colors.HexColor("#E5E5E5")),
                        ("LEFTPADDING", (0, 0), (-1, -1), 9),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                        ("TOPPADDING", (0, 0), (0, 0), 5),
                        ("BOTTOMPADDING", (0, 0), (0, 0), 4),
                        ("TOPPADDING", (0, 1), (0, 1), 5),
                        ("BOTTOMPADDING", (0, 1), (0, 1), 6),
                    ]
                )
            )
            if idx == 0:
                story.append(KeepTogether([sec_bar, Spacer(1, 5), qa_card, Spacer(1, 5)]))
            else:
                story.append(KeepTogether([qa_card, Spacer(1, 5)]))

        story.append(Spacer(1, 4))

    # Quick At-a-Glance Presentation Cheat Sheet at the end of Page 4
    facts_hdr = Table([[Paragraph("Quick Reference — Project Facts At a Glance", s_sec)]], colWidths=[usable_w])
    facts_hdr.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#111111")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    facts_rows = [
        [Paragraph("<b>Application Name</b>", s_a), Paragraph(html.escape(f"{APP_NAME} ({APP_TAGLINE})"), s_a)],
        [Paragraph("<b>Version &amp; Publisher</b>", s_a), Paragraph(html.escape(f"Version {APP_VERSION}  •  {APP_PUBLISHER} (github.com/{APP_PUBLISHER})"), s_a)],
        [Paragraph("<b>Core Technology</b>", s_a), Paragraph("Python 3.13, CustomTkinter, Pandas, NumPy, OpenPyXL, xlrd, Pillow, tkinterdnd2", s_a)],
        [Paragraph("<b>Supported Formats</b>", s_a), Paragraph("Import: .csv, .xlsx, .xls (multi-sheet)  |  Export: Formatted .xlsx &amp; UTF-8 .csv", s_a)],
        [Paragraph("<b>Packaging</b>", s_a), Paragraph("PyInstaller (MiniSort.exe) + Inno Setup 6 (MiniSort_Setup.exe, ~30.7 MB, zero Python required)", s_a)],
        [Paragraph("<b>Quality Assurance</b>", s_a), Paragraph("29 automated Pytest tests (unit, 50k-row performance, UI layout &amp; installer install/uninstall checks)", s_a)],
        [Paragraph("<b>Privacy &amp; Offline</b>", s_a), Paragraph("100% local processing, zero cloud/APIs/accounts, read-only original file protection", s_a)],
    ]
    facts_tbl = Table(facts_rows, colWidths=[44 * mm, usable_w - 44 * mm])
    facts_tbl.setStyle(
        TableStyle(
            [
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F7F7F7")]),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCDCDC")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E5E5")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(KeepTogether([Spacer(1, 4), facts_hdr, Spacer(1, 5), facts_tbl]))

    doc.build(story, onFirstPage=_draw_pdf_chrome, onLaterPages=_draw_pdf_chrome)
    return output_path


def main() -> None:
    docx_out = build_project_docx(DOCS_DIR / "MiniSort_Project_Documentation.docx")
    pdf_out = build_qa_pdf(DOCS_DIR / "MiniSort_Project_QA_Guide.pdf")
    print(f"Created DOCX: {docx_out} ({docx_out.stat().st_size:,} bytes)")
    print(f"Created PDF:  {pdf_out} ({pdf_out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
