import os

import pytest

from accel_csv import gui
from accel_csv.model import (
    default_output_path,
    extract_trb,
    extract_trb_from_text,
    get_downloads_dir,
)


def test_scan_pdf_files_filters(tmp_path):
    for name in ["TRB001-Tranfer.pdf", "TRB002.pdf", "x.txt"]:
        (tmp_path / name).write_text("x", encoding="utf-8")
    got = gui.scan_pdf_files(str(tmp_path))
    assert len(got) == 2
    assert all(p.endswith(".pdf") for p in got)


def test_config_roundtrip(tmp_path, monkeypatch):
    cfg_file = str(tmp_path / "cfg.json")
    monkeypatch.setattr(gui, "CONFIG_PATH", cfg_file)
    gui.save_config({"output_dir": str(tmp_path), "format": "xlsx", "long": 1, "last_files": ["a.pdf"]})
    loaded = gui.load_config()
    assert loaded == {"output_dir": str(tmp_path), "format": "xlsx", "long": 1, "last_files": ["a.pdf"]}


def test_load_config_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(gui, "CONFIG_PATH", str(tmp_path / "nope.json"))
    assert gui.load_config() == {}


def test_load_config_ignores_non_dict_json(tmp_path, monkeypatch):
    cfg = tmp_path / "cfg.json"
    cfg.write_text('["not", "a", "dict"]', encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(cfg))
    assert gui.load_config() == {}


def test_default_output_usable_by_gui():
    path = default_output_path(os.getcwd())
    assert os.path.isdir(os.path.dirname(os.path.abspath(path)))
    assert path.endswith(".csv")


def test_load_config_bad_json(tmp_path, monkeypatch):
    cfg = tmp_path / "cfg.json"
    cfg.write_text("{not valid json", encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(cfg))
    assert gui.load_config() == {}


def test_scan_empty_folder(tmp_path):
    assert gui.scan_pdf_files(str(tmp_path)) == []


def test_config_helpers_read_new_keys(tmp_path):
    cfg = {"output_dir": str(tmp_path), "format": "csv", "long": 1}
    assert gui.config_output_dir(cfg) == str(tmp_path)
    assert gui.config_format(cfg) == "csv"
    assert gui.config_long(cfg) == 1


def test_config_helpers_ignore_old_keys(monkeypatch):
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: r"C:\Downloads")
    cfg = {"xlsx": 1, "output": r"C:\old\out.csv", "long": "bad"}
    assert gui.config_output_dir(cfg) == r"C:\Downloads"
    assert gui.config_format(cfg) == ""
    assert gui.config_long(cfg) == 0


def test_config_format_rejects_unknown_value():
    assert gui.config_format({"format": "pdf"}) == ""


def test_extract_trb_from_text():
    assert extract_trb_from_text("Request_No. TRB018326070900302\n") == "TRB018326070900302"
    assert extract_trb_from_text("Request_No. TRB123") is None
    assert extract_trb_from_text(None) is None
    assert extract_trb_from_text("TRB0183260709003021") is None
    assert extract_trb_from_text("XTRB018326070900302") is None


def test_extract_trb_from_text_prefers_request_no():
    text = "อ้างอิง TRB111111111111111\nRequest_No. TRB018326070900302"
    assert extract_trb_from_text(text) == "TRB018326070900302"


def test_extract_trb_reads_pdf_pages(monkeypatch):
    class FakePage:
        def __init__(self, text):
            self.text = text

        def extract_text(self):
            return self.text

    class FakePdf:
        def __init__(self):
            self.pages = [FakePage("หน้าแรก"), FakePage("Request_No. TRB018326070900302")]

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr("pdfplumber.open", lambda _path: FakePdf())
    assert extract_trb("fake.pdf") == "TRB018326070900302"


def test_extract_trb_returns_none_when_missing(monkeypatch):
    class FakePdf:
        def __init__(self):
            self.pages = []

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr("pdfplumber.open", lambda _path: FakePdf())
    assert extract_trb("fake.pdf") is None


def test_build_base_name_single_trb():
    base, warnings = gui.build_base_name(["a.pdf"], {"a.pdf": "TRB018326070900302"})
    assert base == "TRB018326070900302"
    assert warnings == []


def test_build_base_name_multipart_same_trb():
    paths = ["a.pdf", "b.pdf"]
    trbs = {"a.pdf": "TRB018326071600011", "b.pdf": "TRB018326071600011"}
    base, warnings = gui.build_base_name(paths, trbs)
    assert base == "TRB018326071600011"
    assert warnings == []


def test_build_base_name_multiple_trb_sorted_deterministic():
    paths = ["b.pdf", "a.pdf"]
    trbs = {"b.pdf": "TRB018326071700025", "a.pdf": "TRB018326071600011"}
    base, warnings = gui.build_base_name(paths, trbs)
    assert base == "merged_TRB018326071600011_TRB018326071700025"
    assert warnings
    assert "TRB" in warnings[0]


def test_build_base_name_single_missing_trb_falls_back_to_pdf_name():
    base, warnings = gui.build_base_name(["TRB001-Tranfer.PDF"], {"TRB001-Tranfer.PDF": None})
    assert base == "TRB001-Tranfer"
    assert warnings


def test_build_base_name_multiple_all_missing_trb():
    paths = ["a.pdf", "b.pdf", "c.pdf"]
    base, warnings = gui.build_base_name(paths, {})
    assert base == "merged_3files"
    assert warnings
    assert "a.pdf" in warnings[0]


def test_build_base_name_multiple_with_any_missing_ignores_partial_trb():
    paths = ["a.pdf", "b.pdf"]
    trbs = {"a.pdf": "TRB018326071600011", "b.pdf": None}
    base, warnings = gui.build_base_name(paths, trbs)
    assert base == "merged_2files"
    assert warnings
    assert "b.pdf" in warnings[0]


def test_build_base_name_empty_paths():
    assert gui.build_base_name([], {}) == ("", [])


def test_resolve_output_paths_csv(tmp_path):
    main, long_path = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv")
    assert main == str(tmp_path / "TRB1.csv")
    assert long_path is None


def test_resolve_output_paths_csv_long(tmp_path):
    main, long_path = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv", with_long=True)
    assert main == str(tmp_path / "TRB1.csv")
    assert long_path == str(tmp_path / "TRB1_long.csv")


def test_resolve_output_paths_existing_main_increments(tmp_path):
    (tmp_path / "TRB1.csv").write_text("old", encoding="utf-8")
    main, long_path = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv", with_long=True)
    assert main == str(tmp_path / "TRB1(1).csv")
    assert long_path == str(tmp_path / "TRB1(1)_long.csv")


def test_resolve_output_paths_existing_long_only_increments_both(tmp_path):
    (tmp_path / "TRB1_long.csv").write_text("old", encoding="utf-8")
    main, long_path = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv", with_long=True)
    assert main == str(tmp_path / "TRB1(1).csv")
    assert long_path == str(tmp_path / "TRB1(1)_long.csv")


def test_resolve_output_paths_existing_two_uses_two(tmp_path):
    (tmp_path / "TRB1.csv").write_text("old", encoding="utf-8")
    (tmp_path / "TRB1(1).csv").write_text("old", encoding="utf-8")
    main, long_path = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv")
    assert main == str(tmp_path / "TRB1(2).csv")
    assert long_path is None


def test_resolve_output_paths_xlsx_existing_increments(tmp_path):
    (tmp_path / "TRB1.xlsx").write_text("old", encoding="utf-8")
    main, long_path = gui.resolve_output_paths(str(tmp_path), "TRB1", "xlsx", with_long=True)
    assert main == str(tmp_path / "TRB1(1).xlsx")
    assert long_path is None


def test_resolve_output_paths_rejects_unknown_format(tmp_path):
    with pytest.raises(ValueError, match="unsupported format"):
        gui.resolve_output_paths(str(tmp_path), "TRB1", "pdf")


def test_get_downloads_dir_prefers_existing(tmp_path, monkeypatch):
    home = tmp_path / "u"
    dl = home / "Downloads"
    dl.mkdir(parents=True)
    monkeypatch.setattr("os.path.expanduser", lambda _: str(home))
    assert get_downloads_dir() == str(dl)


def test_get_downloads_dir_fallback_to_home(tmp_path, monkeypatch):
    home = tmp_path / "u2"
    home.mkdir()
    monkeypatch.setattr("os.path.expanduser", lambda _: str(home))
    assert get_downloads_dir() == str(home)


def test_get_downloads_dir_fallback_to_cwd(monkeypatch):
    monkeypatch.setattr("os.path.expanduser", lambda _: "")
    assert get_downloads_dir() == os.getcwd()
