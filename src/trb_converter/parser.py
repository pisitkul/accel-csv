"""Parse IT City stock-transfer PDFs (ใบโอนสินค้า) into {product_code: [serial, ...]}.

The PDF table is drawn with rects/curves, so pdfplumber table extraction is
unusable. We parse words by their x coordinates:
  - Product Code column sits at x0 in [40, 68] (e.g. CO6-010744, MNL-002265).
  - A 'Serial' marker line starts the serial bucket; serial tokens start at
    x0 >= 85 and may wrap onto the following lines.
"""

import os
import re
from collections import OrderedDict

CODE_RE = re.compile(r"^[A-Z]{2,4}\d?-\d{3,7}$")
TOK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*$")
SHIP_RE = re.compile(r"^\d+$")
MIN_SERIAL_LEN = 4

CODE_X0_MIN, CODE_X0_MAX = 40.0, 68.0
SERIAL_X0_MIN = 85.0
SERIAL_MARKER_X0_MIN, SERIAL_MARKER_X0_MAX = 55.0, 75.0
SHIP_X0_MIN, SHIP_X0_MAX = 405.0, 445.0
SHIP_ROW_TOLERANCE = 6.0
SERIAL_LINE_TOLERANCE = 20.0
HEADER_PRODUCT_X0_MIN, HEADER_PRODUCT_X0_MAX = 50.0, 70.0
HEADER_CODE_X0_MIN, HEADER_CODE_X0_MAX = 85.0, 115.0
HEADER_LINE_TOLERANCE = 3.0
DIAG_MAX_SAMPLES = 5


def _is_table_header(items):
    """Return True for the repeated ``No. Product Code ... Status`` header row."""
    has_product = False
    has_code = False
    for x0, text in items:
        if HEADER_PRODUCT_X0_MIN <= x0 <= HEADER_PRODUCT_X0_MAX and text == "Product":
            has_product = True
        elif HEADER_CODE_X0_MIN <= x0 <= HEADER_CODE_X0_MAX and text == "Code":
            has_code = True
    return has_product and has_code


def _dedup_keep_order(seq):
    seen = set()
    out = []
    for item in seq:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _clean_token(text):
    return text.rstrip(",").lstrip(":").strip()


def _extract_ship_counts(lines):
    """Return OrderedDict product_code -> Ship quantity for the page."""
    counts = OrderedDict()
    tops = sorted(lines)
    for top in tops:
        anchor = None
        for x0, text in lines[top]:
            if CODE_X0_MIN <= x0 <= CODE_X0_MAX and CODE_RE.match(text):
                anchor = text
                break
        if anchor is None:
            continue
        ship = None
        for candidate_top in tops:
            if abs(candidate_top - top) > SHIP_ROW_TOLERANCE:
                continue
            for x0, text in lines[candidate_top]:
                if SHIP_X0_MIN <= x0 <= SHIP_X0_MAX and SHIP_RE.match(text):
                    ship = int(text)
                    break
            if ship is not None:
                break
        if ship is not None:
            counts[anchor] = counts.get(anchor, 0) + ship
    return counts


def parse_page_words(words, state=None, page_no=None):
    """Parse the words of one PDF page.

    words: a list of dicts with the keys ``x0``, ``top`` and ``text`` (as
    returned by pdfplumber ``page.extract_words()``).
    state: optional dict carried across pages so an open product/serial
    collection continues onto the next page.
    page_no: optional page number used in warning messages.

    Returns (OrderedDict product_code -> [serial, ...], warnings).
    """
    result = OrderedDict()
    warnings = []

    lines = {}
    for w in words:
        key = round(w["top"], 1)
        lines.setdefault(key, []).append((w["x0"], w["text"]))

    if state is None:
        state = {}
    ship_counts = state.setdefault("ship_counts", OrderedDict())
    for product, count in _extract_ship_counts(lines).items():
        ship_counts[product] = ship_counts.get(product, 0) + count

    current_product = state.get("current_product")
    collecting = state.get("collecting", False)
    header_top = None
    last_serial_top = None

    for top, items in sorted(lines.items()):
        items.sort(key=lambda it: it[0])

        if _is_table_header(items):
            header_top = top
            continue
        if header_top is not None and top - header_top <= HEADER_LINE_TOLERANCE:
            continue

        anchor = None
        for x0, text in items:
            if CODE_X0_MIN <= x0 <= CODE_X0_MAX and CODE_RE.match(text):
                anchor = text
                break
        if anchor is not None:
            current_product = anchor
            result.setdefault(current_product, [])
            collecting = False
            continue

        marker = False
        for x0, text in items:
            if SERIAL_MARKER_X0_MIN <= x0 <= SERIAL_MARKER_X0_MAX and text.strip(" :") == "Serial":
                marker = True
                break

        tokens = []
        rejected = []
        for x0, text in items:
            if x0 < SERIAL_X0_MIN:
                continue
            clean = _clean_token(text)
            if TOK_RE.match(clean) and len(clean) >= MIN_SERIAL_LEN:
                tokens.append(clean)
            elif clean:
                rejected.append(text)

        if current_product is None:
            continue

        if marker:
            collecting = True

        if not collecting:
            continue

        near_last_serial = last_serial_top is not None and top - last_serial_top <= SERIAL_LINE_TOLERANCE
        if marker or tokens or (rejected and near_last_serial):
            last_serial_top = top
            page_prefix = f"หน้า {page_no}: " if page_no is not None else ""
            warnings.extend(
                f"{page_prefix}SKU {current_product}: token ในคอลัมน์ serial ถูกตัดออก '{raw}'" for raw in rejected
            )

        if tokens:
            result.setdefault(current_product, []).extend(tokens)
        elif not marker:
            # Marker-only line keeps the collector open so a wrapped serial
            # list starting on the next line is still captured.
            collecting = False

    state["current_product"] = current_product
    state["collecting"] = collecting

    for product in result:
        result[product] = _dedup_keep_order(result[product])

    return result, warnings


def _candidate_stats(candidates):
    """Summarize a list of (text, x0, in_range) candidates."""
    stats = {
        "count": len(candidates),
        "in_range": sum(1 for _text, _x0, in_range in candidates if in_range),
        "x0_min": None,
        "x0_max": None,
        "samples": [],
    }
    if not candidates:
        return stats
    xs = [round(float(x0), 1) for _text, x0, _in_range in candidates]
    stats["x0_min"] = min(xs)
    stats["x0_max"] = max(xs)
    # Show out-of-range candidates first so layout shifts are easy to spot.
    prioritized = [item for item in candidates if not item[2]] + [item for item in candidates if item[2]]
    stats["samples"] = [
        {"text": text, "x0": round(float(x0), 1), "in_range": bool(in_range)}
        for text, x0, in_range in prioritized[:DIAG_MAX_SAMPLES]
    ]
    return stats


def diagnose_page_words(words, state=None):
    """Return layout candidate statistics for one page of words.

    This is read-only: it does not parse the page into products/serials.
    ``state`` may be shared across pages so serial lines continuing onto the
    next page are still included in the page statistics.
    """
    lines = {}
    for w in words:
        key = round(w["top"], 1)
        lines.setdefault(key, []).append((w["x0"], w["text"]))

    code_candidates = []
    marker_candidates = []
    token_candidates = []
    in_serial_block = bool(state.get("collecting", False)) if state is not None else False
    last_serial_top = None

    for top, items in sorted(lines.items()):
        items.sort(key=lambda it: it[0])
        texts = [text for _x0, text in items]
        if "Product" in texts and "Code" in texts:
            continue

        has_code = False
        marker_any = False
        for x0, text in items:
            if CODE_RE.match(text):
                has_code = True
                code_candidates.append((text, x0, CODE_X0_MIN <= x0 <= CODE_X0_MAX))
            if text.strip(" :") == "Serial":
                marker_any = True
                marker_candidates.append((text, x0, SERIAL_MARKER_X0_MIN <= x0 <= SERIAL_MARKER_X0_MAX))

        if has_code:
            in_serial_block = False
            last_serial_top = None
            continue

        if marker_any:
            in_serial_block = True
        elif in_serial_block and last_serial_top is not None and top - last_serial_top > SERIAL_LINE_TOLERANCE:
            in_serial_block = False

        if not in_serial_block:
            continue

        line_tokens = []
        for x0, text in items:
            if text.strip(" :") == "Serial":
                continue
            clean = _clean_token(text)
            if TOK_RE.match(clean) and len(clean) >= MIN_SERIAL_LEN:
                line_tokens.append((clean, x0, x0 >= SERIAL_X0_MIN))

        if marker_any or line_tokens:
            last_serial_top = top
        else:
            in_serial_block = False
            continue
        token_candidates.extend(line_tokens)

    if state is not None:
        state["collecting"] = in_serial_block

    return {
        "word_count": len(words),
        "scanned": len(words) == 0,
        "categories": {
            "product_code": _candidate_stats(code_candidates),
            "serial_marker": _candidate_stats(marker_candidates),
            "serial_token": _candidate_stats(token_candidates),
        },
    }


def _finalize_parse(result, warnings, state):
    """Deduplicate serials and append post-parse SKU/Ship warnings."""
    for product in result:
        result[product] = _dedup_keep_order(result[product])

    ship_counts = state.get("ship_counts", {})
    for product, serials in result.items():
        ship = ship_counts.get(product)
        if not serials:
            warnings.append(f"SKU {product}: ไม่พบ serial")
        if ship is not None and len(serials) != ship:
            diff = ship - len(serials)
            direction = f"ขาด {diff}" if diff > 0 else f"เกิน {-diff}"
            warnings.append(f"SKU {product}: จำนวน serial {len(serials)} ไม่ตรงกับ Ship {ship} ({direction})")


def parse_pdf(path):
    """Parse a whole PDF (all pages) into {product_code: [serial, ...]}.

    Returns (FileResult, warnings).
    """
    import pdfplumber

    result = OrderedDict()
    warnings = []
    state = {}
    with pdfplumber.open(path) as pdf:
        for page_no, page in enumerate(pdf.pages, 1):
            words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
            page_result, page_warnings = parse_page_words(words, state, page_no=page_no)
            warnings.extend(page_warnings)
            for product, serials in page_result.items():
                result.setdefault(product, []).extend(serials)

    _finalize_parse(result, warnings, state)

    name = os.path.basename(path)
    return result, [f"{name}: {warning}" for warning in warnings]


def diagnose_pdf(path):
    """Diagnose one PDF without writing output or changing parse results.

    Returns a structured dict with per-page candidate statistics plus file
    summary counts (products, serials, warnings).
    """
    import pdfplumber

    result = OrderedDict()
    warnings = []
    state = {}
    diag_state = {}
    pages = []
    with pdfplumber.open(path) as pdf:
        for page_no, page in enumerate(pdf.pages, 1):
            words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
            page_result, page_warnings = parse_page_words(words, state, page_no=page_no)
            warnings.extend(page_warnings)
            for product, serials in page_result.items():
                result.setdefault(product, []).extend(serials)

            page_diag = diagnose_page_words(words, diag_state)
            page_diag["page"] = page_no
            page_diag["products"] = len(page_result)
            page_diag["serials"] = sum(len(serials) for serials in page_result.values())
            page_diag["warnings"] = list(page_warnings)
            pages.append(page_diag)

    _finalize_parse(result, warnings, state)

    name = os.path.basename(path)
    return {
        "file": name,
        "pages": pages,
        "products": len(result),
        "serials": sum(len(serials) for serials in result.values()),
        "warnings": [f"{name}: {warning}" for warning in warnings],
    }


def _format_category_line(filename, page_no, label, stats):
    prefix = f"DIAG {filename}: หน้า {page_no}: {label}: "
    if stats["count"] == 0:
        return prefix + "ไม่พบ"
    line = f"{prefix}พบ {stats['count']} (ในช่วง {stats['in_range']}) x0 {stats['x0_min']:.1f}-{stats['x0_max']:.1f}"
    samples = ", ".join(
        f"{sample['text']}@{sample['x0']:.1f}" + ("" if sample["in_range"] else " [นอกช่วง]")
        for sample in stats["samples"]
    )
    return f"{line} ตัวอย่าง: {samples}"


def format_diagnostic(diagnostic):
    """Format a diagnose_pdf() dict as Thai DIAG lines."""
    filename = diagnostic.get("file", "")
    pages = diagnostic.get("pages", [])
    lines = []
    for page in pages:
        page_no = page.get("page", "?")
        if page.get("scanned"):
            lines.append(f"DIAG {filename}: หน้า {page_no}: ไม่พบข้อความใน PDF (อาจเป็นไฟล์สแกน)")
            continue
        lines.append(
            f"DIAG {filename}: หน้า {page_no}: ข้อความ {page.get('word_count', 0)} คำ, "
            f"products {page.get('products', 0)}, serials {page.get('serials', 0)}"
        )
        categories = page.get("categories", {})
        for key, label in (
            ("product_code", "Product Code"),
            ("serial_marker", "Serial marker"),
            ("serial_token", "serial token"),
        ):
            stats = categories.get(key) or _candidate_stats([])
            lines.append(_format_category_line(filename, page_no, label, stats))
    lines.append(
        f"DIAG {filename}: สรุปไฟล์: {len(pages)} หน้า, products {diagnostic.get('products', 0)}, "
        f"serials {diagnostic.get('serials', 0)}, warnings {len(diagnostic.get('warnings', []))}"
    )
    return lines
