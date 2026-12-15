"""Merge parse results across PDFs and write SKU x Serial matrices."""

import csv
import os
import re
from collections import OrderedDict
from datetime import datetime

from .parser import parse_pdf

TRB_RE = re.compile(r"\bTRB\d{15}\b")
REQUEST_TRB_RE = re.compile(r"Request_No\.\s*(TRB\d{15})\b")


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


def parse_many(paths, progress=None):
    """Parse several PDFs; per-file errors do not stop the batch.

    Returns (FileSet, report). FileSet is an OrderedDict {path: {product: [...]}}.
    report = {'files_ok', 'files_failed', 'errors', 'warnings'}.
    """
    fileset = OrderedDict()
    report = {"files_ok": 0, "files_failed": 0, "errors": [], "warnings": []}
    total = len(paths)
    for index, path in enumerate(paths):
        # Per-file robustness: one bad PDF must not stop the batch.
        try:
            result, warnings = parse_pdf(path)
        except Exception as exc:
            report["files_failed"] += 1
            report["errors"].append((os.path.basename(path), str(exc)))
            if progress:
                progress(index + 1, total, failed=True)
            continue
        fileset[path] = result
        report["files_ok"] += 1
        report["warnings"].extend(warnings)
        if progress:
            progress(index + 1, total, failed=False)
    return fileset, report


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


def long_rows(merged):
    """Yield (SKU, SN) pairs, one serial per row."""
    for product, serials in merged.items():
        for serial in serials:
            yield (product, serial)


def write_csv(headers, rows, path, encoding="utf-8-sig"):
    with open(path, "w", newline="", encoding=encoding) as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


def write_long_csv(merged, path, encoding="utf-8-sig"):
    with open(path, "w", newline="", encoding=encoding) as handle:
        writer = csv.writer(handle)
        writer.writerow(["SKU", "SN"])
        for pair in long_rows(merged):
            writer.writerow(pair)


def write_xlsx(merged, path, with_long_sheet=False):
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
    if with_long_sheet:
        ws2 = wb.create_sheet("Long")
        ws2.append(["SKU", "SN"])
        for pair in long_rows(merged):
            ws2.append(pair)
    wb.save(path)
