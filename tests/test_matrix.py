import os
from datetime import datetime

import accel_csv.model as model
from accel_csv.model import (
    build_matrix,
    collect_pdfs,
    default_output_path,
    long_rows,
    merge,
    parse_many,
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


def test_long_rows():
    merged = {"A": ["1", "2"], "B": []}
    assert list(long_rows(merged)) == [("A", "1"), ("A", "2")]


def test_header_order_first_seen():
    fileset = {
        "b.pdf": {"beta": ["1"]},
        "a.pdf": {"alpha": ["2"]},
    }
    headers, _ = build_matrix(merge(fileset))
    assert headers == ["beta", "alpha"]


def test_collect_pdfs_folder(tmp_path):
    for name in ["TRB018326000001-Tranfer.pdf", "TRB018326000002.pdf", "notes.txt"]:
        (tmp_path / name).write_text("x", encoding="utf-8")
    paths = collect_pdfs([str(tmp_path)])
    assert len(paths) == 2
    assert all(p.endswith(".pdf") for p in paths)


def test_parse_many_isolates_errors(tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_text("not a real pdf", encoding="utf-8")
    fileset, report = parse_many([str(bad)])
    assert report["files_ok"] == 0
    assert report["files_failed"] == 1
    assert len(report["errors"]) == 1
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

    monkeypatch.setattr(model, "parse_pdf", fake_parse_pdf)

    def progress(done, total, failed=False):
        calls.append((done, total, failed))

    fileset, report = model.parse_many(["ok1.pdf", "bad.pdf", "ok2.pdf"], progress=progress)
    assert list(fileset.keys()) == ["ok1.pdf", "ok2.pdf"]
    assert report["files_ok"] == 2
    assert report["files_failed"] == 1
    assert len(report["errors"]) == 1
    assert calls == [(1, 3, False), (2, 3, True), (3, 3, False)]


def test_collect_pdfs_mixed_dir_and_file(tmp_path):
    folder = tmp_path / "d"
    folder.mkdir()
    (folder / "TRB0001.pdf").write_text("x", encoding="utf-8")
    (folder / "TRB0002.pdf").write_text("x", encoding="utf-8")
    direct = tmp_path / "TRB0003.pdf"
    direct.write_text("x", encoding="utf-8")
    paths = collect_pdfs([str(folder), str(direct)])
    assert [os.path.basename(p) for p in paths] == [
        "TRB0001.pdf",
        "TRB0002.pdf",
        "TRB0003.pdf",
    ]


def test_collect_pdfs_keeps_explicit_any_file(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_text("x", encoding="utf-8")
    assert collect_pdfs([str(f)]) == [str(f)]
