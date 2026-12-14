import csv
import importlib.util
import sys

import pytest

from accel_csv.model import write_csv, write_long_csv, write_xlsx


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
    with open(out, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows == [["A", "B"], ["1", "2"]]


def test_write_long_csv(tmp_path):
    merged = {"CO6-010744": ["SPF1", "SPF2"]}
    out = tmp_path / "long.csv"
    write_long_csv(merged, str(out))
    with open(out, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows == [["SKU", "SN"], ["CO6-010744", "SPF1"], ["CO6-010744", "SPF2"]]


def test_write_xlsx(tmp_path):
    _skip_without_openpyxl()
    merged = {"A": ["1", "2"], "B": ["9"]}
    out = tmp_path / "out.xlsx"
    write_xlsx(merged, str(out), with_long_sheet=True)
    assert out.exists() and out.stat().st_size > 0

    from openpyxl import load_workbook

    wb = load_workbook(str(out))
    assert wb.sheetnames == ["Matrix", "Long"]
    ws = wb["Matrix"]
    assert [c.value for c in ws[1]] == ["A", "B"]
    assert [c.value for c in ws[2]] == ["1", "9"]


def test_write_csv_header_only(tmp_path):
    out = tmp_path / "out.csv"
    write_csv(["A", "B"], [], str(out))
    assert out.read_bytes().startswith(b"\xef\xbb\xbf")
    with open(out, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows == [["A", "B"]]


def test_write_csv_overwrites_existing(tmp_path):
    out = tmp_path / "out.csv"
    write_csv(["A", "B"], [["1", "2"]], str(out))
    write_csv(["X"], [["9"]], str(out))
    with open(out, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows == [["X"], ["9"]]


def test_write_xlsx_without_long_sheet(tmp_path):
    _skip_without_openpyxl()
    merged = {"A": ["1"]}
    out = tmp_path / "out.xlsx"
    write_xlsx(merged, str(out), with_long_sheet=False)

    from openpyxl import load_workbook

    wb = load_workbook(str(out))
    assert wb.sheetnames == ["Matrix"]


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
