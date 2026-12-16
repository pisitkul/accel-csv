import random
import sys
from types import SimpleNamespace

from conftest import word

from trb_converter.parser import CODE_RE, MIN_SERIAL_LEN, TOK_RE, parse_page_words, parse_pdf


def anchor_row(top, num, code):
    """A typical product row: No. / Product Code / name / counts / status."""
    return [
        word(36, str(num), top),
        word(54, code, top),
        word(225, "สินค้า-ทดสอบ", top),
        word(383, "1", top),
        word(422, "1", top),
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
    page1 = anchor_row(780, 1, "CO6-011514") + serial_line(792, [(86, ":SPF64Q8WL")])
    page2 = [*table_header(60), word(86, "SPF64Q8AU", 100), word(160, "SPF64Q8BV", 100)]
    fake_pdfplumber(monkeypatch, [page1, page2])

    result, warnings = parse_pdf("unused.pdf")

    assert result == {"CO6-011514": ["SPF64Q8WL", "SPF64Q8AU", "SPF64Q8BV"]}
    assert warnings == []


def test_serial_list_starts_on_next_page_after_anchor_only_page(monkeypatch):
    page1 = anchor_row(780, 1, "CO6-010744")
    page2 = table_header(60) + serial_line(100, [(86, ":SPF64Q8AU"), (160, "SPF64Q8BV")])
    fake_pdfplumber(monkeypatch, [page1, page2])

    result, warnings = parse_pdf("unused.pdf")

    assert result == {"CO6-010744": ["SPF64Q8AU", "SPF64Q8BV"]}
    assert warnings == []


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
