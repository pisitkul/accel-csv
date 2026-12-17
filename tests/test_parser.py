import random
import sys
from types import SimpleNamespace

from conftest import word

from trb_converter.parser import (
    CODE_RE,
    MIN_SERIAL_LEN,
    TOK_RE,
    diagnose_page_words,
    diagnose_pdf,
    format_diagnostic,
    parse_page_words,
    parse_pdf,
)


def anchor_row(top, num, code, ship=1):
    """A typical product row: No. / Product Code / name / counts / status."""
    return [
        word(36, str(num), top),
        word(54, code, top),
        word(225, "สินค้า-ทดสอบ", top),
        word(383, "1", top),
        word(422, str(ship), top),
        word(461, "TRB01832600001", top),
        word(550, "Shipped", top),
    ]


def serial_line(top, tokens):
    """A 'Serial' marker line; tokens are (x0, text) pairs."""
    items = [word(63, "Serial", top)]
    for x0, text in tokens:
        items.append(word(x0, text, top))
    return items


def test_single_product_single_serial():
    words = anchor_row(100, 1, "CO6-010744") + serial_line(112, [(86, ":SPF64Q8WL")])
    result, _ = parse_page_words(words)
    assert result == {"CO6-010744": ["SPF64Q8WL"]}


def test_multiple_serials_on_one_line():
    words = anchor_row(100, 1, "CO6-011269") + serial_line(112, [(86, ":K2509N0029701,"), (152, "K2509N0029691")])
    result, _ = parse_page_words(words)
    assert result == {"CO6-011269": ["K2509N0029701", "K2509N0029691"]}


def test_serial_list_wraps_to_next_line():
    words = anchor_row(100, 1, "CO6-011514")
    words += serial_line(112, [(86, ":TCNRCX02E75051C,"), (160, "TCNRCX02E373510,")])
    words += [(word(86, "TCNRCX02E804513", 120))]
    result, _ = parse_page_words(words)
    assert result == {"CO6-011514": ["TCNRCX02E75051C", "TCNRCX02E373510", "TCNRCX02E804513"]}


def test_transfer_no_and_status_not_collected():
    words = anchor_row(100, 1, "MNL-002265")
    words += [
        word(461, "TRB01832608080044", 112),
        word(550, "Shipped", 112),
    ]
    result, _ = parse_page_words(words)
    assert result == {"MNL-002265": []}


def test_product_without_serial_has_empty_bucket():
    words = anchor_row(100, 1, "CEI-010329")
    result, _ = parse_page_words(words)
    assert result == {"CEI-010329": []}


def test_signature_block_noise_ignored():
    words = anchor_row(100, 1, "PR1-000123") + serial_line(112, [(86, ":X8JVP0001")])
    words += [
        word(28, "ผู้อนุมัติ", 800),
        word(120, "วันที่", 810),
        word(160, "____________", 810),
        word(28, "จำนวนกล่อง", 820),
    ]
    result, _ = parse_page_words(words)
    assert result == {"PR1-000123": ["X8JVP0001"]}


def test_product_code_header_not_parsed_as_anchor():
    words = [
        word(26, "No.", 60),
        word(58, "Product", 60),
        word(100, "Code", 60),
        word(146, "Barcode", 60),
        word(265, "Product", 60),
        word(379, "Order", 60),
        word(419, "Ship", 60),
        word(461, "Transfer", 60),
        word(539, "Status", 60),
    ]
    result, _ = parse_page_words(words)
    assert result == {}


def test_serial_tokens_with_dash_only_alnum():
    words = anchor_row(100, 1, "CO6-011759") + serial_line(112, [(86, ":E72063B6L-0001,"), (170, "912315C")])
    result, _ = parse_page_words(words)
    assert result == {"CO6-011759": ["E72063B6L-0001", "912315C"]}


def test_multiple_products_keep_order():
    words = anchor_row(100, 1, "CO6-010744") + serial_line(112, [(86, ":SPF64Q8WL")])
    words += anchor_row(200, 2, "MNL-002265") + serial_line(212, [(86, ":MMV4PST001")])
    result, _ = parse_page_words(words)
    assert list(result.keys()) == ["CO6-010744", "MNL-002265"]
    assert result["MNL-002265"] == ["MMV4PST001"]


def test_duplicate_serial_in_same_page_deduped():
    words = anchor_row(100, 1, "CO6-010744")
    words += serial_line(112, [(86, ":SPF64Q8WL")])
    words += serial_line(212, [(86, ":SPF64Q8WL")])  # same product repeats
    result, _ = parse_page_words(words)
    assert result == {"CO6-010744": ["SPF64Q8WL"]}


def test_serial_x0_boundary_collected_at_85():
    words = anchor_row(100, 1, "CO6-010744")
    words += serial_line(112, [(85.0, ":AAA00001"), (84.9, "AAA00002")])
    result, _ = parse_page_words(words)
    assert result == {"CO6-010744": ["AAA00001"]}


def test_short_serial_tokens_ignored():
    words = anchor_row(100, 1, "CO6-010744") + serial_line(112, [(86, ":ABC1234"), (170, "XYZ"), (220, "AB")])
    result, _ = parse_page_words(words)
    assert result == {"CO6-010744": ["ABC1234"]}


def test_noise_among_serials_skipped():
    words = anchor_row(100, 1, "CO6-010744") + serial_line(
        112,
        [
            (86, ":GOOD0001,"),
            (160, "สินค้าทดสอบ"),
            (200, "1,234.5"),
            (240, "GOOD0002"),
        ],
    )
    result, _ = parse_page_words(words)
    assert result == {"CO6-010744": ["GOOD0001", "GOOD0002"]}


def test_serial_marker_colon_forms():
    for marker_text in ("Serial:", ":Serial", "Serial :"):
        words = anchor_row(100, 1, "CO6-011269")
        words += [word(63, marker_text, 112), word(86, ":SSOOKK0001", 120)]
        result, _ = parse_page_words(words)
        assert result["CO6-011269"] == ["SSOOKK0001"], marker_text


def test_empty_page_returns_nothing():
    result, warnings = parse_page_words([])
    assert result == {}
    assert warnings == []


def test_rejected_serial_tokens_reported():
    words = anchor_row(100, 1, "CO6-010744", ship=1)
    words += serial_line(112, [(86, ":GOOD0001,"), (160, "XYZ"), (200, "BAD@TOKEN")])
    result, warnings = parse_page_words(words, page_no=2)
    assert result == {"CO6-010744": ["GOOD0001"]}
    assert warnings == [
        "หน้า 2: SKU CO6-010744: token ในคอลัมน์ serial ถูกตัดออก 'XYZ'",
        "หน้า 2: SKU CO6-010744: token ในคอลัมน์ serial ถูกตัดออก 'BAD@TOKEN'",
    ]


def test_rejected_tokens_outside_serial_collection_not_reported():
    words = anchor_row(100, 1, "CO6-010744")
    words += [word(160, "BAD@TOKEN", 105)]
    result, warnings = parse_page_words(words)
    assert result == {"CO6-010744": []}
    assert warnings == []


def test_rejected_token_only_wrapped_serial_line_reported():
    words = anchor_row(100, 1, "CO6-010744", ship=1)
    words += serial_line(112, [(86, ":GOOD0001")])
    words += [word(160, "BAD@TOKEN", 122)]
    result, warnings = parse_page_words(words, page_no=1)
    assert result == {"CO6-010744": ["GOOD0001"]}
    assert warnings == [
        "หน้า 1: SKU CO6-010744: token ในคอลัมน์ serial ถูกตัดออก 'BAD@TOKEN'",
    ]


def test_signature_block_tokens_after_last_serial_not_reported():
    words = anchor_row(100, 1, "CO6-012345", ship=1)
    words += serial_line(112, [(86, ":5CG5522Y93")])
    words += [
        word(316.5, "ผู้อนุมัติ", 174.8),
        word(343.4, "/", 174.8),
        word(399.8, "_", 174.8),
        word(406.6, "_", 174.8),
    ]
    result, warnings = parse_page_words(words, page_no=1)
    assert result == {"CO6-012345": ["5CG5522Y93"]}
    assert warnings == []


def test_barcode_digits_on_anchor_row_not_collected():
    words = anchor_row(100, 1, "CO6-010744")
    words += [word(146, "4901789012345", 100)]
    result, _ = parse_page_words(words)
    assert result == {"CO6-010744": []}


def test_anchor_resets_previous_collector():
    words = anchor_row(100, 1, "CO6-011514")
    words += serial_line(112, [(86, ":TCNCX0001,"), (160, "TCNCX0002")])
    words += anchor_row(200, 2, "MNL-002512")
    result, _ = parse_page_words(words)
    assert result == {
        "CO6-011514": ["TCNCX0001", "TCNCX0002"],
        "MNL-002512": [],
    }


def table_header(top):
    """Repeated table header row, including the slightly-offset Barcode cell."""
    return [
        word(26, "No.", top),
        word(58, "Product", top),
        word(100.1, "Code", top),
        word(146, "Barcode", top + 1.0),
        word(265.4, "Product", top),
        word(307.5, "Name", top),
        word(378.7, "Order", top),
        word(419.5, "Ship", top),
        word(461, "Transfer", top),
        word(506, "No.", top),
        word(538.9, "Status", top),
    ]


class _FakePage:
    def __init__(self, words):
        self._words = words

    def extract_words(self, **_kwargs):
        return self._words


class _FakePdf:
    def __init__(self, pages):
        self.pages = pages

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_pdfplumber(monkeypatch, pages):
    fake = SimpleNamespace(open=lambda _path: _FakePdf([_FakePage(p) for p in pages]))
    monkeypatch.setitem(sys.modules, "pdfplumber", fake)


def test_serials_continue_on_next_page_without_repeated_anchor(monkeypatch):
    page1 = anchor_row(780, 1, "CO6-011514", ship=3) + serial_line(792, [(86, ":SPF64Q8WL")])
    page2 = [*table_header(60), word(86, "SPF64Q8AU", 100), word(160, "SPF64Q8BV", 100)]
    fake_pdfplumber(monkeypatch, [page1, page2])

    result, warnings = parse_pdf("unused.pdf")

    assert result == {"CO6-011514": ["SPF64Q8WL", "SPF64Q8AU", "SPF64Q8BV"]}
    assert warnings == []


def test_serial_list_starts_on_next_page_after_anchor_only_page(monkeypatch):
    page1 = anchor_row(780, 1, "CO6-010744", ship=2)
    page2 = table_header(60) + serial_line(100, [(86, ":SPF64Q8AU"), (160, "SPF64Q8BV")])
    fake_pdfplumber(monkeypatch, [page1, page2])

    result, warnings = parse_pdf("unused.pdf")

    assert result == {"CO6-010744": ["SPF64Q8AU", "SPF64Q8BV"]}
    assert warnings == []


def test_parse_pdf_reports_empty_serial_and_ship_mismatch(monkeypatch, tmp_path):
    page = []
    page += anchor_row(100, 1, "CO6-010744", ship=3)
    page += serial_line(112, [(86, ":S0001,"), (160, "S0002")])
    page += anchor_row(200, 2, "MNL-002265", ship=1)
    page += anchor_row(300, 3, "CEI-010329", ship=2)
    page += serial_line(312, [(86, ":T0001,"), (160, "T0002,"), (240, "T0003")])
    fake_pdfplumber(monkeypatch, [page])

    result, warnings = parse_pdf(str(tmp_path / "TRB-test.pdf"))

    assert result == {
        "CO6-010744": ["S0001", "S0002"],
        "MNL-002265": [],
        "CEI-010329": ["T0001", "T0002", "T0003"],
    }
    assert warnings == [
        "TRB-test.pdf: SKU CO6-010744: จำนวน serial 2 ไม่ตรงกับ Ship 3 (ขาด 1)",
        "TRB-test.pdf: SKU MNL-002265: ไม่พบ serial",
        "TRB-test.pdf: SKU MNL-002265: จำนวน serial 0 ไม่ตรงกับ Ship 1 (ขาด 1)",
        "TRB-test.pdf: SKU CEI-010329: จำนวน serial 3 ไม่ตรงกับ Ship 2 (เกิน 1)",
    ]


def test_parse_pdf_skips_ship_check_when_ship_missing(monkeypatch):
    page = [w for w in anchor_row(100, 1, "CO6-010744") if w["x0"] != 422.0]
    page += serial_line(112, [(86, ":S0001")])
    fake_pdfplumber(monkeypatch, [page])

    result, warnings = parse_pdf("unused.pdf")

    assert result == {"CO6-010744": ["S0001"]}
    assert warnings == []


def test_parse_pdf_reads_ship_above_anchor_line(monkeypatch):
    page = anchor_row(100, 1, "CO6-010744", ship=2)
    for item in page:
        if item["x0"] == 422.0:
            item["top"] = 99.5
    page += serial_line(112, [(86, ":S0001")])
    fake_pdfplumber(monkeypatch, [page])

    result, warnings = parse_pdf("unused.pdf")

    assert result == {"CO6-010744": ["S0001"]}
    assert warnings == [
        "unused.pdf: SKU CO6-010744: จำนวน serial 1 ไม่ตรงกับ Ship 2 (ขาด 1)",
    ]


def test_parse_pdf_reports_rejected_tokens_with_filename(monkeypatch, tmp_path):
    page = anchor_row(100, 1, "CO6-010744", ship=1)
    page += serial_line(112, [(86, ":GOOD0001,"), (170, "BAD@TOKEN")])
    fake_pdfplumber(monkeypatch, [page])

    result, warnings = parse_pdf(str(tmp_path / "TRB-x.pdf"))

    assert result == {"CO6-010744": ["GOOD0001"]}
    assert warnings == [
        "TRB-x.pdf: หน้า 1: SKU CO6-010744: token ในคอลัมน์ serial ถูกตัดออก 'BAD@TOKEN'",
    ]


def test_diagnose_page_words_reports_candidates():
    words = table_header(60)
    words += anchor_row(100, 1, "CO6-010744", ship=2)
    words += serial_line(112, [(86, ":S0001"), (160, "S0002")])
    diag = diagnose_page_words(words)
    assert diag["word_count"] == len(words)
    assert diag["scanned"] is False
    assert diag["categories"]["product_code"] == {
        "count": 1,
        "in_range": 1,
        "x0_min": 54.0,
        "x0_max": 54.0,
        "samples": [{"text": "CO6-010744", "x0": 54.0, "in_range": True}],
    }
    assert diag["categories"]["serial_marker"] == {
        "count": 1,
        "in_range": 1,
        "x0_min": 63.0,
        "x0_max": 63.0,
        "samples": [{"text": "Serial", "x0": 63.0, "in_range": True}],
    }
    assert diag["categories"]["serial_token"] == {
        "count": 2,
        "in_range": 2,
        "x0_min": 86.0,
        "x0_max": 160.0,
        "samples": [
            {"text": "S0001", "x0": 86.0, "in_range": True},
            {"text": "S0002", "x0": 160.0, "in_range": True},
        ],
    }


def test_diagnose_page_words_reports_shifted_layout():
    words = [
        word(80, "CO6-010744", 100),
        word(100, "Serial", 112),
        word(120, ":S0001,", 112),
        word(78, ":S0002", 124),
    ]
    diag = diagnose_page_words(words)
    code = diag["categories"]["product_code"]
    assert code == {
        "count": 1,
        "in_range": 0,
        "x0_min": 80.0,
        "x0_max": 80.0,
        "samples": [{"text": "CO6-010744", "x0": 80.0, "in_range": False}],
    }
    marker = diag["categories"]["serial_marker"]
    assert marker == {
        "count": 1,
        "in_range": 0,
        "x0_min": 100.0,
        "x0_max": 100.0,
        "samples": [{"text": "Serial", "x0": 100.0, "in_range": False}],
    }
    token = diag["categories"]["serial_token"]
    assert token == {
        "count": 2,
        "in_range": 1,
        "x0_min": 78.0,
        "x0_max": 120.0,
        "samples": [
            {"text": "S0002", "x0": 78.0, "in_range": False},
            {"text": "S0001", "x0": 120.0, "in_range": True},
        ],
    }


def test_diagnose_page_words_empty_page_is_scanned():
    empty_stats = {"count": 0, "in_range": 0, "x0_min": None, "x0_max": None, "samples": []}
    assert diagnose_page_words([]) == {
        "word_count": 0,
        "scanned": True,
        "categories": {
            "product_code": empty_stats,
            "serial_marker": empty_stats,
            "serial_token": empty_stats,
        },
    }


def test_diagnose_page_words_closes_serial_block():
    words = serial_line(112, [(86, ":S0001")])
    words += [word(86, "XYZ", 150), word(86, "S0002", 162)]
    diag = diagnose_page_words(words)
    assert diag["categories"]["serial_token"]["count"] == 1

    words = [word(63, "Serial", 100), word(86, "XYZ", 112), word(86, "S0003", 124)]
    diag = diagnose_page_words(words)
    assert diag["categories"]["serial_marker"]["count"] == 1
    assert diag["categories"]["serial_token"]["count"] == 0


def test_diagnose_page_words_keeps_serial_block_across_vertical_gap():
    words = serial_line(112, [(86, ":S0001")])
    words += [word(86, "S0002", 200)]
    diag = diagnose_page_words(words)
    stats = diag["categories"]["serial_token"]
    assert stats["count"] == 2
    assert [sample["text"] for sample in stats["samples"]] == ["S0001", "S0002"]


def test_diagnose_page_words_skips_repeated_header_with_tolerance():
    state = {}
    page1 = anchor_row(780, 1, "CO6-011514", ship=2) + serial_line(792, [(86, ":SPF64Q8WL")])
    diag1 = diagnose_page_words(page1, state)
    assert diag1["categories"]["serial_token"]["count"] == 1
    assert state == {"collecting": True}

    page2 = [*table_header(60), word(86, "SPF64Q8AU", 100)]
    diag2 = diagnose_page_words(page2, state)
    stats = diag2["categories"]["serial_token"]
    assert stats["count"] == 1
    assert [sample["text"] for sample in stats["samples"]] == ["SPF64Q8AU"]
    assert state == {"collecting": True}


def test_diagnose_page_words_carries_serial_block_across_pages():
    state = {}
    page1 = diagnose_page_words([word(63, "Serial", 100)], state)
    assert page1["categories"]["serial_token"]["count"] == 0
    assert state == {"collecting": True}

    page2 = diagnose_page_words([word(86, "S0001", 40)], state)
    assert page2["categories"]["serial_token"]["count"] == 1
    assert state == {"collecting": True}


def test_diagnose_page_words_samples_cap_and_prioritize_out_of_range():
    tokens = [(80, ":LEFT001")] + [(86 + index * 50, f"S{index:04d}") for index in range(6)]
    diag = diagnose_page_words(serial_line(112, tokens))
    stats = diag["categories"]["serial_token"]
    assert stats["count"] == 7
    assert stats["in_range"] == 6
    assert stats["x0_min"] == 80.0
    assert stats["x0_max"] == 336.0
    assert stats["samples"][0] == {"text": "LEFT001", "x0": 80.0, "in_range": False}
    assert [sample["text"] for sample in stats["samples"]] == [
        "LEFT001",
        "S0000",
        "S0001",
        "S0002",
        "S0003",
    ]


def test_diagnose_pdf_and_format_diagnostic(monkeypatch, tmp_path):
    page1 = table_header(60)
    page1 += anchor_row(100, 1, "CO6-010744", ship=1)
    page1 += serial_line(112, [(86, ":S0001")])
    fake_pdfplumber(monkeypatch, [page1, []])

    diag = diagnose_pdf(str(tmp_path / "TRB-diag.pdf"))

    assert diag["file"] == "TRB-diag.pdf"
    assert diag["products"] == 1
    assert diag["serials"] == 1
    assert diag["warnings"] == []
    assert [page["page"] for page in diag["pages"]] == [1, 2]
    assert diag["pages"][0]["scanned"] is False
    assert diag["pages"][0]["products"] == 1
    assert diag["pages"][0]["serials"] == 1
    assert diag["pages"][0]["warnings"] == []
    assert diag["pages"][1]["scanned"] is True
    assert format_diagnostic(diag) == [
        f"DIAG TRB-diag.pdf: หน้า 1: ข้อความ {len(page1)} คำ, products 1, serials 1",
        "DIAG TRB-diag.pdf: หน้า 1: Product Code: พบ 1 (ในช่วง 1) x0 54.0-54.0 ตัวอย่าง: CO6-010744@54.0",
        "DIAG TRB-diag.pdf: หน้า 1: Serial marker: พบ 1 (ในช่วง 1) x0 63.0-63.0 ตัวอย่าง: Serial@63.0",
        "DIAG TRB-diag.pdf: หน้า 1: serial token: พบ 1 (ในช่วง 1) x0 86.0-86.0 ตัวอย่าง: S0001@86.0",
        "DIAG TRB-diag.pdf: หน้า 2: ไม่พบข้อความใน PDF (อาจเป็นไฟล์สแกน)",
        "DIAG TRB-diag.pdf: สรุปไฟล์: 2 หน้า, products 1, serials 1, warnings 0",
    ]


def test_diagnose_pdf_shifted_layout_has_diagnostic_without_parse(monkeypatch, tmp_path):
    page = [
        word(80, "CO6-010744", 100),
        word(100, "Serial", 112),
        word(120, ":S0001,", 112),
    ]
    fake_pdfplumber(monkeypatch, [page])

    diag = diagnose_pdf(str(tmp_path / "TRB-shift.pdf"))

    assert diag["products"] == 0
    assert diag["serials"] == 0
    lines = format_diagnostic(diag)
    assert lines[1] == (
        "DIAG TRB-shift.pdf: หน้า 1: Product Code: พบ 1 (ในช่วง 0) x0 80.0-80.0 ตัวอย่าง: CO6-010744@80.0 [นอกช่วง]"
    )
    assert lines[2] == (
        "DIAG TRB-shift.pdf: หน้า 1: Serial marker: พบ 1 (ในช่วง 0) x0 100.0-100.0 ตัวอย่าง: Serial@100.0 [นอกช่วง]"
    )
    assert lines[3] == ("DIAG TRB-shift.pdf: หน้า 1: serial token: พบ 1 (ในช่วง 1) x0 120.0-120.0 ตัวอย่าง: S0001@120.0")


def test_format_diagnostic_missing_categories():
    empty_stats = {"count": 0, "in_range": 0, "x0_min": None, "x0_max": None, "samples": []}
    diagnostic = {
        "file": "plain.pdf",
        "pages": [
            {
                "page": 1,
                "word_count": 1,
                "scanned": False,
                "categories": {
                    "product_code": empty_stats,
                    "serial_marker": empty_stats,
                    "serial_token": empty_stats,
                },
            }
        ],
        "products": 0,
        "serials": 0,
        "warnings": [],
    }
    lines = format_diagnostic(diagnostic)
    assert lines == [
        "DIAG plain.pdf: หน้า 1: ข้อความ 1 คำ, products 0, serials 0",
        "DIAG plain.pdf: หน้า 1: Product Code: ไม่พบ",
        "DIAG plain.pdf: หน้า 1: Serial marker: ไม่พบ",
        "DIAG plain.pdf: หน้า 1: serial token: ไม่พบ",
        "DIAG plain.pdf: สรุปไฟล์: 1 หน้า, products 0, serials 0, warnings 0",
    ]

    sparse = {
        "file": "sparse.pdf",
        "pages": [{"page": 1, "categories": {}}],
    }
    assert format_diagnostic(sparse) == [
        "DIAG sparse.pdf: หน้า 1: ข้อความ 0 คำ, products 0, serials 0",
        "DIAG sparse.pdf: หน้า 1: Product Code: ไม่พบ",
        "DIAG sparse.pdf: หน้า 1: Serial marker: ไม่พบ",
        "DIAG sparse.pdf: หน้า 1: serial token: ไม่พบ",
        "DIAG sparse.pdf: สรุปไฟล์: 1 หน้า, products 0, serials 0, warnings 0",
    ]


def test_diagnose_pdf_collects_page_and_final_warnings(monkeypatch, tmp_path):
    page = anchor_row(100, 1, "CO6-010744", ship=3)
    page += serial_line(112, [(86, ":S0001,"), (160, "S0001"), (220, "BAD@TOKEN")])
    fake_pdfplumber(monkeypatch, [page])

    diag = diagnose_pdf(str(tmp_path / "TRB-warn.pdf"))

    assert diag["products"] == 1
    assert diag["serials"] == 1
    assert diag["pages"][0]["warnings"] == [
        "หน้า 1: SKU CO6-010744: token ในคอลัมน์ serial ถูกตัดออก 'BAD@TOKEN'",
    ]
    assert diag["warnings"] == [
        "TRB-warn.pdf: หน้า 1: SKU CO6-010744: token ในคอลัมน์ serial ถูกตัดออก 'BAD@TOKEN'",
        "TRB-warn.pdf: SKU CO6-010744: จำนวน serial 1 ไม่ตรงกับ Ship 3 (ขาด 2)",
    ]


def test_fuzz_random_layouts_keep_invariants():
    rng = random.Random(20260809)
    pool = [
        "Serial",
        ":",
        ",",
        "สินค้าทดสอบ",
        "ผู้อนุมัติ",
        "จำนวนกล่อง",
        "Shipped",
        "1.01",
        "ABC",
        "AB",
        "SPF64Q8WL",
        "X8JVP0001",
        "912315C",
        "9916C01292BA21AHGL76454",
        "TCNCX02E75051C",
        "TRB018326080040",
        "ผู้",
    ]
    for _ in range(30):
        words = []
        top = 30.0
        for _ in range(rng.randint(1, 6)):
            for _ in range(rng.randint(1, 10)):
                x0 = rng.uniform(8, 560)
                text = rng.choice(pool)
                words.append({"x0": x0, "top": top, "text": text})
            top += rng.uniform(8, 30)
        result, _ = parse_page_words(words)
        for product, serials in result.items():
            assert CODE_RE.match(product)
            for serial in serials:
                assert len(serial) >= MIN_SERIAL_LEN
                assert TOK_RE.match(serial)
