"""Merge parse results across PDFs and write SKU x Serial matrices."""

import csv
import os
import re
from collections import OrderedDict
from datetime import datetime

from .parser import diagnose_pdf, format_diagnostic, parse_pdf

TRB_RE = re.compile(r"\bTRB\d{15}\b")
REQUEST_TRB_RE = re.compile(r"Request_No\.\s*(TRB\d{15})\b")
TRANSFER_MARKERS = ("Request_No.", "Product Code", "Serial", "ใบโอน")

FILE_ERROR_MESSAGES = {
    "corrupt": "ไฟล์เสียหรืออ่านไม่ได้",
    "password": "ไฟล์ถูกเข้ารหัสหรือต้องรหัสผ่าน",
    "not_transfer": "ไม่ใช่ไฟล์ PDF ใบโอนสินค้า",
    "empty": "อ่านได้ 0 รายการ (ไม่พบ Product Code / Serial)",
}


def format_file_error(filename, code, detail=None):
    """Return a readable Thai error message that includes the filename."""
    base = FILE_ERROR_MESSAGES.get(code, "อ่านไฟล์ไม่สำเร็จ")
    if detail:
        base = f"{base} ({detail})"
    return f"{filename}: {base}"


def preflight_pdf(path):
    """Check a file before parsing.

    Returns None when the file looks usable, otherwise ``(code, message)``.
    The code is one of ``corrupt``, ``password`` or ``not_transfer`` and the
    message is ready to show to a non-technical user (no raw exception text).
    """
    name = os.path.basename(path)
    try:
        if not os.path.isfile(path):
            return "corrupt", format_file_error(name, "corrupt", "ไม่พบไฟล์")
        if os.path.getsize(path) == 0:
            return "corrupt", format_file_error(name, "corrupt", "ไฟล์ว่าง")
        with open(path, "rb") as handle:
            header = handle.read(5)
    except OSError:
        return "corrupt", format_file_error(name, "corrupt")

    if header != b"%PDF-":
        return "not_transfer", format_file_error(name, "not_transfer", "ไม่ใช่ไฟล์ PDF")

    try:
        import pdfplumber
        from pdfminer.pdfdocument import PDFEncryptionError
    except Exception:
        return "corrupt", format_file_error(name, "corrupt", "อ่านไลบรารี PDF ไม่สำเร็จ")

    try:
        with pdfplumber.open(path) as pdf:
            len(pdf.pages)
    except PDFEncryptionError:
        return "password", format_file_error(name, "password")
    except Exception:
        return "corrupt", format_file_error(name, "corrupt")
    return None


def _looks_like_transfer_pdf(path):
    """Return True when the PDF text contains stock-transfer markers."""
    try:
        import pdfplumber

        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                if TRB_RE.search(text) or any(marker in text for marker in TRANSFER_MARKERS):
                    return True
    except Exception:
        return False
    return False


def extract_trb_from_text(text):
    """Return the Request_No. TRB number in text, or None."""
    text = text or ""
    match = REQUEST_TRB_RE.search(text)
    if match:
        return match.group(1)
    match = TRB_RE.search(text)
    return match.group(0) if match else None


def extract_trb(path):
    """Return the Request_No. TRB number from a PDF, or None."""
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            trb = extract_trb_from_text(page.extract_text())
            if trb:
                return trb
    return None


def default_output_path(base_dir, now=None):
    """Return an auto output path like '<base_dir>/accel_YYYYMMDD_HHMM.csv'."""
    now = now or datetime.now()
    name = "accel_{}.csv".format(now.strftime("%Y%m%d_%H%M"))
    return os.path.join(base_dir, name)


def get_downloads_dir():
    """Return the user's Downloads folder, falling back to home, then cwd."""
    home = os.path.expanduser("~")
    downloads = os.path.join(home, "Downloads")
    if home and os.path.isdir(downloads):
        return downloads
    if home:
        return home
    return os.getcwd()


def _record_file_error(report, path, code, message=None):
    report["files_failed"] += 1
    name = os.path.basename(path)
    if message is not None:
        prefix = f"{name}: "
        if message.startswith(prefix):
            message = message[len(prefix) :]
    else:
        message = FILE_ERROR_MESSAGES[code]
    report["errors"].append((name, message))


def parse_many(paths, progress=None):
    """Parse several PDFs; per-file errors do not stop the batch.

    Returns (FileSet, report). FileSet is an OrderedDict {path: {product: [...]}}.
    report = {'files_ok', 'files_failed', 'errors', 'warnings'}.
    ``errors`` contains ``(filename, readable_message)`` tuples.
    """
    fileset = OrderedDict()
    report = {"files_ok": 0, "files_failed": 0, "errors": [], "warnings": []}
    total = len(paths)
    for index, path in enumerate(paths):
        # Per-file robustness: one bad PDF must not stop the batch.
        failed = False
        problem = preflight_pdf(path)
        if problem is not None:
            code, message = problem
            _record_file_error(report, path, code, message)
            failed = True
        else:
            try:
                result, warnings = parse_pdf(path)
            except Exception:
                _record_file_error(report, path, "corrupt")
                failed = True
            else:
                if not result:
                    code = "empty" if _looks_like_transfer_pdf(path) else "not_transfer"
                    _record_file_error(report, path, code)
                    failed = True
                else:
                    fileset[path] = result
                    report["files_ok"] += 1
                    report["warnings"].extend(warnings)
        if progress:
            progress(index + 1, total, failed=failed)
    return fileset, report


def diagnose_many(paths, progress=None):
    """Dry-run diagnostics for several PDFs without writing any files.

    Mirrors parse_many's preflight/error isolation. Returns a report dict with
    per-file diagnostics plus batch totals. Diagnostics are kept even when a
    PDF parses to zero items so the user can see why.
    """
    diagnostics = []
    report = {
        "diagnostics": diagnostics,
        "files_ok": 0,
        "files_failed": 0,
        "pages": 0,
        "products": 0,
        "serials": 0,
        "warnings": [],
        "errors": [],
    }
    total = len(paths)
    for index, path in enumerate(paths):
        failed = False
        problem = preflight_pdf(path)
        if problem is not None:
            code, message = problem
            _record_file_error(report, path, code, message)
            failed = True
        else:
            try:
                diagnostic = diagnose_pdf(path)
            except Exception:
                _record_file_error(report, path, "corrupt")
                failed = True
            else:
                diagnostics.append(diagnostic)
                report["pages"] += len(diagnostic["pages"])
                report["products"] += diagnostic["products"]
                report["serials"] += diagnostic["serials"]
                report["warnings"].extend(diagnostic["warnings"])
                if diagnostic["products"] == 0:
                    code = "empty" if _looks_like_transfer_pdf(path) else "not_transfer"
                    _record_file_error(report, path, code)
                    failed = True
                else:
                    report["files_ok"] += 1
        if progress:
            progress(index + 1, total, failed=failed)
    return report


def format_diagnostic_report(report):
    """Format a diagnose_many() report as Thai DIAG lines for display."""
    total = report.get("files_ok", 0) + report.get("files_failed", 0)
    lines = [
        f"DIAG สรุป: ไฟล์ทั้งหมด {total} (สำเร็จ {report.get('files_ok', 0)}, "
        f"ล้มเหลว {report.get('files_failed', 0)}), หน้า {report.get('pages', 0)}, "
        f"products {report.get('products', 0)}, serials {report.get('serials', 0)}, "
        f"warnings {len(report.get('warnings', []))}, errors {len(report.get('errors', []))}"
    ]
    for diagnostic in report.get("diagnostics", []):
        lines.extend(format_diagnostic(diagnostic))
    return lines


def merge(fileset):
    """Deduplicate by (product, serial) across pages and files."""
    merged = OrderedDict()
    seen = set()
    for result in fileset.values():
        for product, serials in result.items():
            bucket = merged.setdefault(product, [])
            for serial in serials:
                key = (product, serial)
                if key in seen:
                    continue
                seen.add(key)
                bucket.append(serial)
    return merged


def build_matrix(merged):
    """Return (headers, rows) for the SKU x Serial matrix."""
    headers = list(merged.keys())
    nrows = max((len(v) for v in merged.values()), default=0)
    rows = [[merged[h][i] if i < len(merged[h]) else "" for h in headers] for i in range(nrows)]
    return headers, rows


def write_csv(headers, rows, path, encoding="utf-8-sig"):
    with open(path, "w", newline="", encoding=encoding) as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


def write_xlsx(merged, path):
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise RuntimeError("openpyxl is required to write .xlsx output. Install it with: pip install openpyxl") from exc

    headers, rows = build_matrix(merged)
    wb = Workbook()
    ws = wb.active
    ws.title = "Matrix"
    ws.append(headers)
    for row in rows:
        ws.append(row)
    wb.save(path)
