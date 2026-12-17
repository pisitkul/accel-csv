import csv
import importlib.util
import sys

import pytest

from trb_converter.model import write_csv, write_xlsx


def _skip_without_openpyxl():
    # Skip only when openpyxl is really absent (e.g. the CI job that uninstalls it).
    # An installed-but-broken openpyxl must fail the test, not silently skip it.
    if importlib.util.find_spec("openpyxl") is None:
        pytest.skip("openpyxl is not installed")


def test_write_csv_utf8_sig(tmp_path):
    out = tmp_path / "out.csv"
    write_csv(["A", "B"], [["1", "2"]], str(out))
    raw = out.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM = utf-8-sig
    with open(out, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows == [["A", "B"], ["1", "2"]]


def test_write_xlsx(tmp_path):
    _skip_without_openpyxl()
    merged = {"A": ["1", "2"], "B": ["9"]}
    out = tmp_path / "out.xlsx"
    write_xlsx(merged, str(out))
    assert out.exists()
    assert out.stat().st_size > 0

    from openpyxl import load_workbook

    wb = load_workbook(str(out))
    assert wb.sheetnames == ["Matrix"]
    ws = wb["Matrix"]
    assert [c.value for c in ws[1]] == ["A", "B"]
    assert [c.value for c in ws[2]] == ["1", "9"]


def test_write_csv_header_only(tmp_path):
    out = tmp_path / "out.csv"
    write_csv(["A", "B"], [], str(out))
    assert out.read_bytes().startswith(b"\xef\xbb\xbf")
    with open(out, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows == [["A", "B"]]


def test_write_csv_overwrites_existing(tmp_path):
    out = tmp_path / "out.csv"
    write_csv(["A", "B"], [["1", "2"]], str(out))
    write_csv(["X"], [["9"]], str(out))
    with open(out, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows == [["X"], ["9"]]


def test_write_xlsx_without_openpyxl(tmp_path, monkeypatch):
    # A None entry in sys.modules makes "import openpyxl" raise ImportError,
    # simulating a machine where the optional dependency is not installed.
    monkeypatch.setitem(sys.modules, "openpyxl", None)
    out = tmp_path / "out.xlsx"

    with pytest.raises(RuntimeError) as excinfo:
        write_xlsx({"A": ["1"]}, str(out))

    message = str(excinfo.value)
    assert "openpyxl is required" in message
    assert "pip install openpyxl" in message
    assert isinstance(excinfo.value.__cause__, ImportError)
    assert not out.exists()
