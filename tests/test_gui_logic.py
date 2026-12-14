import os

from accel_csv import gui
from accel_csv.model import default_output_path, get_downloads_dir


def test_scan_pdf_files_filters(tmp_path):
    for name in ["TRB001-Tranfer.pdf", "TRB002.pdf", "x.txt"]:
        (tmp_path / name).write_text("x", encoding="utf-8")
    got = gui.scan_pdf_files(str(tmp_path))
    assert len(got) == 2
    assert all(p.endswith(".pdf") for p in got)


def test_config_roundtrip(tmp_path, monkeypatch):
    cfg_file = str(tmp_path / "cfg.json")
    monkeypatch.setattr(gui, "CONFIG_PATH", cfg_file)
    gui.save_config({"xlsx": 1, "long": 0, "last_files": ["a.pdf"]})
    loaded = gui.load_config()
    assert loaded == {"xlsx": 1, "long": 0, "last_files": ["a.pdf"]}


def test_load_config_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(gui, "CONFIG_PATH", str(tmp_path / "nope.json"))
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
