"""Parse IT City stock-transfer PDFs (ใบโอนสินค้า) into {product_code: [serial, ...]}.

The PDF table is drawn with rects/curves, so pdfplumber table extraction is
unusable. We parse words by their x coordinates:
  - Product Code column sits at x0 in [40, 68] (e.g. CO6-010744, MNL-002265).
  - A 'Serial' marker line starts the serial bucket; serial tokens start at
    x0 >= 85 and may wrap onto the following lines.
"""

import re
from collections import OrderedDict

CODE_RE = re.compile(r"^[A-Z]{2,4}\d?-\d{3,7}$")
TOK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*$")
MIN_SERIAL_LEN = 4

CODE_X0_MIN, CODE_X0_MAX = 40.0, 68.0
SERIAL_X0_MIN = 85.0
SERIAL_MARKER_X0_MIN, SERIAL_MARKER_X0_MAX = 55.0, 75.0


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


def parse_page_words(words):
    """Parse the words of one PDF page.

    words: a list of dicts with the keys ``x0``, ``top`` and ``text`` (as
    returned by pdfplumber ``page.extract_words()``).

    Returns (OrderedDict product_code -> [serial, ...], warnings).
    """
    result = OrderedDict()
    warnings = []

    lines = {}
    for w in words:
        key = round(w["top"], 1)
        lines.setdefault(key, []).append((w["x0"], w["text"]))

    current_product = None
    collecting = False

    for _top, items in sorted(lines.items()):
        items.sort(key=lambda it: it[0])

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
        for x0, text in items:
            if x0 < SERIAL_X0_MIN:
                continue
            clean = _clean_token(text)
            if TOK_RE.match(clean) and len(clean) >= MIN_SERIAL_LEN:
                tokens.append(clean)

        if current_product is None:
            continue

        if marker:
            collecting = True

        if not collecting:
            continue

        if tokens:
            result[current_product].extend(tokens)
        elif not marker:
            # Marker-only line keeps the collector open so a wrapped serial
            # list starting on the next line is still captured.
            collecting = False

    for product in result:
        result[product] = _dedup_keep_order(result[product])

    return result, warnings


def parse_pdf(path):
    """Parse a whole PDF (all pages) into {product_code: [serial, ...]}.

    Returns (FileResult, warnings).
    """
    import pdfplumber

    result = OrderedDict()
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
            page_result, _ = parse_page_words(words)
            for product, serials in page_result.items():
                result.setdefault(product, []).extend(serials)

    for product in result:
        result[product] = _dedup_keep_order(result[product])
    return result, []
