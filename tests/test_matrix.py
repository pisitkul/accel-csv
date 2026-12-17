import os
from datetime import datetime

import trb_converter.model as model
from trb_converter.model import (
    build_matrix,
    default_output_path,
    diagnose_many,
    format_diagnostic_report,
    format_file_error,
    merge,
    parse_many,
    preflight_pdf,
)


def test_merge_dedup_across_files():
    fileset = {
        "f1.pdf": {"CO6-010744": ["SPF64Q8W", "S1"]},
        "f2.pdf": {"CO6-010744": ["SPF64Q8W"], "MNL-002265": ["XMV001"]},
    }
    merged = merge(fileset)
    assert merged == {
        "CO6-010744": ["SPF64Q8W", "S1"],
        "MNL-002265": ["XMV001"],
    }


def test_build_matrix_shapes_and_empty():
    fileset = {"x.pdf": {"A": ["1", "2", "3"], "B": ["9"]}}
    headers, rows = build_matrix(merge(fileset))
    assert headers == ["A", "B"]
    assert len(rows) == 3
    assert rows == [["1", "9"], ["2", ""], ["3", ""]]


def test_header_order_first_seen():
    fileset = {
        "b.pdf": {"beta": ["1"]},
        "a.pdf": {"alpha": ["2"]},
    }
    headers, _ = build_matrix(merge(fileset))
    assert headers == ["beta", "alpha"]


def test_parse_many_isolates_errors(tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_text("not a real pdf", encoding="utf-8")
    fileset, report = parse_many([str(bad)])
    assert report["files_ok"] == 0
    assert report["files_failed"] == 1
    assert len(report["errors"]) == 1
    assert report["errors"][0][0] == "bad.pdf"
    assert "ไม่ใช่ไฟล์ PDF" in report["errors"][0][1]
    assert fileset == {}


def test_default_output_name():
    path = default_output_path(r"C:\tmp", now=datetime(2026, 8, 9, 1, 2, 3))
    assert os.path.basename(path) == "accel_20260809_0102.csv"


def test_merge_empty_fileset():
    assert merge({}) == {}


def test_build_matrix_empty_merged():
    headers, rows = build_matrix({})
    assert headers == []
    assert rows == []


def test_merge_keeps_serial_under_different_products():
    fileset = {
        "a.pdf": {"P1": ["SAME001"]},
        "b.pdf": {"P2": ["SAME001"]},
    }
    merged = merge(fileset)
    assert merged == {"P1": ["SAME001"], "P2": ["SAME001"]}


def test_parse_many_progress_callback(monkeypatch):
    calls = []

    def fake_parse_pdf(path):
        if path == "bad.pdf":
            raise ValueError("broken pdf")
        return {"PROD": ["SN1"]}, []

    monkeypatch.setattr(model, "preflight_pdf", lambda _path: None)
    monkeypatch.setattr(model, "parse_pdf", fake_parse_pdf)

    def progress(done, total, failed=False):
        calls.append((done, total, failed))

    fileset, report = model.parse_many(["ok1.pdf", "bad.pdf", "ok2.pdf"], progress=progress)
    assert list(fileset.keys()) == ["ok1.pdf", "ok2.pdf"]
    assert report["files_ok"] == 2
    assert report["files_failed"] == 1
    assert len(report["errors"]) == 1
    assert report["errors"][0] == ("bad.pdf", "ไฟล์เสียหรืออ่านไม่ได้")
    assert "broken pdf" not in report["errors"][0][1]
    assert calls == [(1, 3, False), (2, 3, True), (3, 3, False)]


def test_parse_many_collects_parse_warnings(monkeypatch):
    monkeypatch.setattr(model, "preflight_pdf", lambda _path: None)
    monkeypatch.setattr(
        model,
        "parse_pdf",
        lambda _path: ({"PROD": ["SN1"]}, ["a.pdf: SKU PROD: ไม่พบ serial"]),
    )
    fileset, report = model.parse_many(["a.pdf"])
    assert fileset == {"a.pdf": {"PROD": ["SN1"]}}
    assert report["warnings"] == ["a.pdf: SKU PROD: ไม่พบ serial"]


def _fake_diagnostic(name, products=1, serials=1, warnings=None, scanned=False):
    empty = {"count": 0, "in_range": 0, "x0_min": None, "x0_max": None, "samples": []}
    page_products = 0 if scanned else products
    page_serials = 0 if scanned else serials
    return {
        "file": name,
        "pages": [
            {
                "page": 1,
                "word_count": 0 if scanned else 10,
                "scanned": scanned,
                "categories": {
                    "product_code": dict(empty),
                    "serial_marker": dict(empty),
                    "serial_token": dict(empty),
                },
                "products": page_products,
                "serials": page_serials,
                "warnings": [],
            }
        ],
        "products": products,
        "serials": serials,
        "warnings": list(warnings or []),
    }


def test_diagnose_many_mixed_batch_and_progress(monkeypatch):
    def fake_preflight(path):
        if path == "bad.pdf":
            return "corrupt", "bad.pdf: ไฟล์เสียหรืออ่านไม่ได้ (ไฟล์ว่าง)"
        return None

    def fake_diagnose(path):
        if path == "good.pdf":
            return _fake_diagnostic("good.pdf", serials=2, warnings=["good.pdf: W1"])
        if path == "empty.pdf":
            return _fake_diagnostic("empty.pdf", products=0, serials=0, warnings=["empty.pdf: W2"])
        if path == "plain.pdf":
            return _fake_diagnostic("plain.pdf", products=0, serials=0, scanned=True)
        raise ValueError("broken pdf")

    monkeypatch.setattr(model, "preflight_pdf", fake_preflight)
    monkeypatch.setattr(model, "diagnose_pdf", fake_diagnose)
    monkeypatch.setattr(model, "_looks_like_transfer_pdf", lambda path: path == "empty.pdf")

    calls = []

    def progress(done, total, failed=False):
        calls.append((done, total, failed))

    report = diagnose_many(
        ["good.pdf", "empty.pdf", "plain.pdf", "bad.pdf", "boom.pdf"],
        progress=progress,
    )

    assert report["files_ok"] == 1
    assert report["files_failed"] == 4
    assert report["pages"] == 3
    assert report["products"] == 1
    assert report["serials"] == 2
    assert report["warnings"] == ["good.pdf: W1", "empty.pdf: W2"]
    assert report["errors"] == [
        ("empty.pdf", "อ่านได้ 0 รายการ (ไม่พบ Product Code / Serial)"),
        ("plain.pdf", "ไม่ใช่ไฟล์ PDF ใบโอนสินค้า"),
        ("bad.pdf", "ไฟล์เสียหรืออ่านไม่ได้ (ไฟล์ว่าง)"),
        ("boom.pdf", "ไฟล์เสียหรืออ่านไม่ได้"),
    ]
    assert [diagnostic["file"] for diagnostic in report["diagnostics"]] == [
        "good.pdf",
        "empty.pdf",
        "plain.pdf",
    ]
    assert calls == [(1, 5, False), (2, 5, True), (3, 5, True), (4, 5, True), (5, 5, True)]

    lines = format_diagnostic_report(report)
    assert lines[0] == ("DIAG สรุป: ไฟล์ทั้งหมด 5 (สำเร็จ 1, ล้มเหลว 4), หน้า 3, products 1, serials 2, warnings 2, errors 4")
    assert "DIAG good.pdf: สรุปไฟล์: 1 หน้า, products 1, serials 2, warnings 1" in lines
    assert "DIAG plain.pdf: หน้า 1: ไม่พบข้อความใน PDF (อาจเป็นไฟล์สแกน)" in lines

    no_progress_report = diagnose_many(["good.pdf"])
    assert no_progress_report["files_ok"] == 1
    assert no_progress_report["products"] == 1


def test_format_file_error_includes_filename_and_detail():
    message = format_file_error("bad.pdf", "corrupt", "ทดสอบ")
    assert message == "bad.pdf: ไฟล์เสียหรืออ่านไม่ได้ (ทดสอบ)"
    assert format_file_error("x.pdf", "unknown") == "x.pdf: อ่านไฟล์ไม่สำเร็จ"


def test_preflight_pdf_missing_file(tmp_path):
    code, message = preflight_pdf(str(tmp_path / "missing.pdf"))
    assert code == "corrupt"
    assert "missing.pdf" in message
    assert "ไม่พบไฟล์" in message


def test_preflight_pdf_empty_file(tmp_path):
    empty = tmp_path / "empty.pdf"
    empty.write_bytes(b"")
    code, message = preflight_pdf(str(empty))
    assert code == "corrupt"
    assert "empty.pdf" in message
    assert "ไฟล์ว่าง" in message


def test_preflight_pdf_non_pdf_file(tmp_path):
    bad = tmp_path / "note.pdf"
    bad.write_bytes(b"hello world")
    code, message = preflight_pdf(str(bad))
    assert code == "not_transfer"
    assert "note.pdf" in message
    assert "ไม่ใช่ไฟล์ PDF" in message


def test_preflight_pdf_corrupt_pdf(tmp_path):
    bad = tmp_path / "broken.pdf"
    bad.write_bytes(b"%PDF-1.4\nthis is not a valid pdf")
    code, message = preflight_pdf(str(bad))
    assert code == "corrupt"
    assert "broken.pdf" in message
    assert "ไฟล์เสีย" in message


def test_preflight_pdf_password_protected(tmp_path, monkeypatch):
    secret = tmp_path / "secret.pdf"
    secret.write_bytes(b"%PDF-1.4\nencrypted")
    from pdfminer.pdfdocument import PDFPasswordIncorrect

    def raise_password(_path):
        raise PDFPasswordIncorrect("secret")

    monkeypatch.setattr("pdfplumber.open", raise_password)
    code, message = preflight_pdf(str(secret))
    assert code == "password"
    assert "secret.pdf" in message
    assert "รหัสผ่าน" in message


def test_preflight_pdf_accepts_openable_pdf(tmp_path, monkeypatch):
    good = tmp_path / "good.pdf"
    good.write_bytes(b"%PDF-1.4\n")

    class FakePdf:
        def __init__(self):
            self.pages = [object()]

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr("pdfplumber.open", lambda _path: FakePdf())
    assert preflight_pdf(str(good)) is None


def test_parse_many_empty_transfer_pdf_reports_zero_items(monkeypatch):
    monkeypatch.setattr(model, "preflight_pdf", lambda _path: None)
    monkeypatch.setattr(model, "parse_pdf", lambda _path: ({}, []))
    monkeypatch.setattr(model, "_looks_like_transfer_pdf", lambda _path: True)
    fileset, report = model.parse_many(["empty.pdf"])
    assert fileset == {}
    assert report["files_failed"] == 1
    assert report["errors"] == [("empty.pdf", "อ่านได้ 0 รายการ (ไม่พบ Product Code / Serial)")]


def test_parse_many_plain_pdf_reports_not_transfer(monkeypatch):
    monkeypatch.setattr(model, "preflight_pdf", lambda _path: None)
    monkeypatch.setattr(model, "parse_pdf", lambda _path: ({}, []))
    monkeypatch.setattr(model, "_looks_like_transfer_pdf", lambda _path: False)
    fileset, report = model.parse_many(["letter.pdf"])
    assert fileset == {}
    assert report["files_failed"] == 1
    assert report["errors"] == [("letter.pdf", "ไม่ใช่ไฟล์ PDF ใบโอนสินค้า")]


def test_parse_many_continues_after_preflight_error(monkeypatch):
    def fake_preflight(path):
        if path == "bad.pdf":
            return "corrupt", "bad.pdf: ไฟล์เสียหรืออ่านไม่ได้ (ไฟล์ว่าง)"
        return None

    monkeypatch.setattr(model, "preflight_pdf", fake_preflight)
    monkeypatch.setattr(model, "parse_pdf", lambda _path: ({"PROD": ["SN1"]}, []))
    fileset, report = model.parse_many(["ok.pdf", "bad.pdf"])
    assert list(fileset) == ["ok.pdf"]
    assert report["files_ok"] == 1
    assert report["files_failed"] == 1
    assert report["errors"] == [("bad.pdf", "ไฟล์เสียหรืออ่านไม่ได้ (ไฟล์ว่าง)")]


def test_looks_like_transfer_pdf_detects_markers(monkeypatch):
    class FakePage:
        def __init__(self, text):
            self.text = text

        def extract_text(self):
            return self.text

    class FakePdf:
        def __init__(self, pages):
            self.pages = [FakePage(text) for text in pages]

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr("pdfplumber.open", lambda _path: FakePdf(["hello"]))
    assert model._looks_like_transfer_pdf("x.pdf") is False
    monkeypatch.setattr("pdfplumber.open", lambda _path: FakePdf(["TRB"]))
    assert model._looks_like_transfer_pdf("x.pdf") is False
    monkeypatch.setattr("pdfplumber.open", lambda _path: FakePdf(["TRB018326070900302"]))
    assert model._looks_like_transfer_pdf("x.pdf") is True
    monkeypatch.setattr("pdfplumber.open", lambda _path: FakePdf(["Request_No. TRB018326070900302"]))
    assert model._looks_like_transfer_pdf("x.pdf") is True

    def broken(_path):
        raise RuntimeError("boom")

    monkeypatch.setattr("pdfplumber.open", broken)
    assert model._looks_like_transfer_pdf("x.pdf") is False
