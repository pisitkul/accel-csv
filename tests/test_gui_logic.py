import json
import os
import sys

import pytest

from trb_converter import gui
from trb_converter.model import (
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
    assert gui.save_config({"output_dir": str(tmp_path), "format": "xlsx", "last_files": ["a.pdf"]}) is True
    loaded = gui.load_config()
    assert loaded == {"output_dir": str(tmp_path), "format": "xlsx", "last_files": ["a.pdf"]}


def test_default_config_path_is_in_user_config_dir():
    expected = os.path.join(gui.user_config_dir("trb-converter", appauthor=False, roaming=True), "gui_config.json")
    assert expected == gui.CONFIG_PATH
    assert os.path.dirname(os.path.abspath(gui.CONFIG_PATH)) != os.path.dirname(os.path.abspath(gui.__file__))
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        assert appdata, "APPDATA must be set on Windows"
        assert os.path.abspath(gui.CONFIG_PATH).startswith(os.path.abspath(appdata) + os.sep)


def test_previous_config_path_points_to_legacy_appdata_dir():
    expected = os.path.join(gui.user_config_dir("accel-csv", appauthor=False, roaming=True), "gui_config.json")
    assert expected == gui.PREVIOUS_CONFIG_PATH
    assert os.path.abspath(gui.PREVIOUS_CONFIG_PATH) != os.path.abspath(gui.CONFIG_PATH)


def test_load_config_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(gui, "CONFIG_PATH", str(tmp_path / "nope.json"))
    monkeypatch.setattr(gui, "PREVIOUS_CONFIG_PATH", str(tmp_path / "previous-nope.json"))
    monkeypatch.setattr(gui, "LEGACY_CONFIG_PATH", str(tmp_path / "legacy-nope.json"))
    assert gui.load_config() == {}


def test_load_config_falls_back_to_legacy_when_new_missing(tmp_path, monkeypatch):
    legacy = tmp_path / "legacy" / "gui_config.json"
    legacy.parent.mkdir()
    data = {"output_dir": str(tmp_path), "format": "xlsx", "long": 1}
    legacy.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(tmp_path / "new" / "gui_config.json"))
    monkeypatch.setattr(gui, "PREVIOUS_CONFIG_PATH", str(tmp_path / "previous-nope.json"))
    monkeypatch.setattr(gui, "LEGACY_CONFIG_PATH", str(legacy))

    assert gui.load_config() == data
    assert legacy.exists(), "legacy config must not be deleted on read"


def test_load_config_falls_back_to_previous_appdata_when_new_missing(tmp_path, monkeypatch):
    previous = tmp_path / "previous" / "gui_config.json"
    previous.parent.mkdir()
    data = {"output_dir": str(tmp_path), "format": "xlsx"}
    previous.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(tmp_path / "new" / "gui_config.json"))
    monkeypatch.setattr(gui, "PREVIOUS_CONFIG_PATH", str(previous))
    monkeypatch.setattr(gui, "LEGACY_CONFIG_PATH", str(tmp_path / "legacy-nope.json"))

    assert gui.load_config() == data
    assert previous.exists(), "previous config must not be deleted on read"


def test_load_config_prefers_previous_appdata_over_package_legacy(tmp_path, monkeypatch):
    previous = tmp_path / "previous.json"
    previous.write_text('{"format": "xlsx"}', encoding="utf-8")
    legacy = tmp_path / "legacy.json"
    legacy.write_text('{"format": "csv"}', encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(tmp_path / "new" / "gui_config.json"))
    monkeypatch.setattr(gui, "PREVIOUS_CONFIG_PATH", str(previous))
    monkeypatch.setattr(gui, "LEGACY_CONFIG_PATH", str(legacy))

    assert gui.load_config() == {"format": "xlsx"}


def test_config_loads_without_long_and_ignores_stale_long_key(tmp_path, monkeypatch):
    cfg = tmp_path / "cfg.json"
    cfg.write_text(json.dumps({"output_dir": str(tmp_path), "format": "csv", "long": 1}), encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(cfg))

    loaded = gui.load_config()
    assert gui.config_output_dir(loaded) == str(tmp_path)
    assert gui.config_format(loaded) == "csv"


def test_load_config_prefers_new_over_legacy(tmp_path, monkeypatch):
    previous = tmp_path / "previous.json"
    previous.write_text('{"format": "csv"}', encoding="utf-8")
    legacy = tmp_path / "legacy.json"
    legacy.write_text('{"format": "csv"}', encoding="utf-8")
    new = tmp_path / "new" / "gui_config.json"
    new.parent.mkdir()
    new.write_text('{"format": "xlsx"}', encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(new))
    monkeypatch.setattr(gui, "PREVIOUS_CONFIG_PATH", str(previous))
    monkeypatch.setattr(gui, "LEGACY_CONFIG_PATH", str(legacy))

    assert gui.load_config() == {"format": "xlsx"}


def test_save_config_writes_new_path_and_preserves_legacy(tmp_path, monkeypatch):
    legacy = tmp_path / "legacy.json"
    legacy_text = '{"format": "csv", "long": 1}'
    legacy.write_text(legacy_text, encoding="utf-8")
    new = tmp_path / "new" / "nested" / "gui_config.json"
    monkeypatch.setattr(gui, "CONFIG_PATH", str(new))
    monkeypatch.setattr(gui, "LEGACY_CONFIG_PATH", str(legacy))

    assert gui.save_config({"format": "xlsx"}) is True

    assert json.loads(new.read_text(encoding="utf-8")) == {"format": "xlsx"}
    assert legacy.read_text(encoding="utf-8") == legacy_text
    assert legacy.exists()


def test_save_config_writes_new_path_and_preserves_previous_appdata(tmp_path, monkeypatch):
    previous = tmp_path / "previous.json"
    previous_text = '{"format": "csv"}'
    previous.write_text(previous_text, encoding="utf-8")
    new = tmp_path / "new" / "gui_config.json"
    monkeypatch.setattr(gui, "CONFIG_PATH", str(new))
    monkeypatch.setattr(gui, "PREVIOUS_CONFIG_PATH", str(previous))

    assert gui.save_config({"format": "xlsx"}) is True

    assert json.loads(new.read_text(encoding="utf-8")) == {"format": "xlsx"}
    assert previous.read_text(encoding="utf-8") == previous_text


def test_save_config_creates_missing_parent_directory(tmp_path, monkeypatch):
    new = tmp_path / "a" / "b" / "gui_config.json"
    monkeypatch.setattr(gui, "CONFIG_PATH", str(new))
    monkeypatch.setattr(gui, "LEGACY_CONFIG_PATH", str(tmp_path / "legacy-nope.json"))

    assert gui.save_config({"format": "csv"}) is True

    assert new.exists()
    assert json.loads(new.read_text(encoding="utf-8")) == {"format": "csv"}


def test_save_config_does_not_raise_when_directory_cannot_be_created(tmp_path, monkeypatch):
    blocker = tmp_path / "cannot"
    blocker.write_text("file blocks the directory", encoding="utf-8")
    new = blocker / "gui_config.json"
    monkeypatch.setattr(gui, "CONFIG_PATH", str(new))
    errors = []

    assert gui.save_config({"format": "csv"}, on_error=errors.append) is False
    assert not new.exists()
    assert len(errors) == 1
    assert errors[0].startswith(f"{new}: ")
    assert len(errors[0]) > len(f"{new}: ")


def test_save_config_ignores_errors_raised_by_on_error(tmp_path, monkeypatch):
    blocker = tmp_path / "cannot"
    blocker.write_text("file blocks the directory", encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(blocker / "gui_config.json"))

    def boom(_detail):
        raise RuntimeError("callback failed")

    assert gui.save_config({"format": "csv"}, on_error=boom) is False


def test_save_config_returns_false_when_file_cannot_be_opened(tmp_path, monkeypatch):
    new = tmp_path / "as_dir"
    new.mkdir()
    monkeypatch.setattr(gui, "CONFIG_PATH", str(new))
    errors = []

    assert gui.save_config({"format": "csv"}, on_error=errors.append) is False
    assert len(errors) == 1
    assert errors[0].startswith(f"{new}: ")
    assert len(errors[0]) > len(f"{new}: ")
    assert gui.save_config({"format": "csv"}) is False


def test_legacy_config_with_old_keys_falls_back_without_crashing(tmp_path, monkeypatch):
    legacy = tmp_path / "legacy.json"
    legacy.write_text(json.dumps({"output": r"C:\old\out.csv", "xlsx": 1}), encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(tmp_path / "new" / "gui_config.json"))
    monkeypatch.setattr(gui, "PREVIOUS_CONFIG_PATH", str(tmp_path / "previous-nope.json"))
    monkeypatch.setattr(gui, "LEGACY_CONFIG_PATH", str(legacy))
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: r"C:\Downloads")

    loaded = gui.load_config()
    assert gui.config_output_dir(loaded) == r"C:\Downloads"
    assert gui.config_format(loaded) == ""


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


def test_config_helpers_ignore_old_keys(monkeypatch):
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: r"C:\Downloads")
    cfg = {"xlsx": 1, "output": r"C:\old\out.csv", "long": "bad"}
    assert gui.config_output_dir(cfg) == r"C:\Downloads"
    assert gui.config_format(cfg) == ""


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


def test_build_base_name_single_missing_trb_without_pdf_suffix_keeps_name():
    base, warnings = gui.build_base_name(["note.txt"], {"note.txt": None})
    assert base == "note.txt"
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
    main = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv")
    assert main == str(tmp_path / "TRB1.csv")


def test_resolve_output_paths_existing_main_increments(tmp_path):
    (tmp_path / "TRB1.csv").write_text("old", encoding="utf-8")
    main = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv")
    assert main == str(tmp_path / "TRB1(1).csv")


def test_resolve_output_paths_ignores_existing_long_csv(tmp_path):
    (tmp_path / "TRB1_long.csv").write_text("old", encoding="utf-8")
    main = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv")
    assert main == str(tmp_path / "TRB1.csv")


def test_resolve_output_paths_existing_two_uses_two(tmp_path):
    (tmp_path / "TRB1.csv").write_text("old", encoding="utf-8")
    (tmp_path / "TRB1(1).csv").write_text("old", encoding="utf-8")
    main = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv")
    assert main == str(tmp_path / "TRB1(2).csv")


def test_resolve_output_paths_xlsx_existing_increments(tmp_path):
    (tmp_path / "TRB1.xlsx").write_text("old", encoding="utf-8")
    main = gui.resolve_output_paths(str(tmp_path), "TRB1", "xlsx")
    assert main == str(tmp_path / "TRB1(1).xlsx")


def test_resolve_output_paths_accepts_injected_exists_predicate(tmp_path):
    taken = {os.path.join(str(tmp_path), "TRB1.csv")}
    main = gui.resolve_output_paths(str(tmp_path), "TRB1", "csv", exists=lambda path: path in taken)
    assert main == os.path.join(str(tmp_path), "TRB1(1).csv")


def test_refresh_list_without_status_attribute_is_safe():
    class FakeListbox:
        def __init__(self):
            self.items = []

        def delete(self, *_args):
            self.items.clear()

        def insert(self, _index, value):
            self.items.append(value)

    fake = gui.App.__new__(gui.App)
    fake.pdf_paths = [os.path.join("dir", "a.pdf"), os.path.join("dir", "b.pdf")]
    fake.listbox = FakeListbox()

    fake._refresh_list()

    assert fake.listbox.items == ["a.pdf", "b.pdf"]
    assert not hasattr(fake, "status")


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


def test_resource_base_uses_repo_root_when_not_frozen(monkeypatch):
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    expected = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(gui.__file__))))
    expected_icon = os.path.join(expected, "assets", "icon.ico")
    assert expected == gui._resource_base()
    assert expected_icon == gui.ICON_PATH
    assert os.path.exists(gui.ICON_PATH)


def test_resource_base_uses_meipass_when_frozen(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert gui._resource_base() == str(tmp_path)


def test_apply_window_icon_calls_iconbitmap_with_default(tmp_path):
    icon = tmp_path / "icon.ico"
    icon.write_bytes(b"ico")
    calls = []

    class FakeRoot:
        def iconbitmap(self, **kwargs):
            calls.append(kwargs)

    assert gui.apply_window_icon(FakeRoot(), icon_path=str(icon)) is True
    assert calls == [{"default": str(icon)}]


def test_apply_window_icon_returns_false_when_missing(tmp_path):
    class FakeRoot:
        def iconbitmap(self, **_kwargs):
            raise AssertionError("iconbitmap must not be called for missing file")

    assert gui.apply_window_icon(FakeRoot(), icon_path=str(tmp_path / "missing.ico")) is False


def test_apply_window_icon_returns_false_when_tk_rejects_icon(tmp_path):
    icon = tmp_path / "icon.ico"
    icon.write_bytes(b"not a real ico")

    class FakeRoot:
        def iconbitmap(self, **_kwargs):
            raise RuntimeError("bad icon")

    assert gui.apply_window_icon(FakeRoot(), icon_path=str(icon)) is False


def test_apply_window_icon_default_uses_icon_path():
    calls = []

    class FakeRoot:
        def iconbitmap(self, **kwargs):
            calls.append(kwargs)

    assert gui.apply_window_icon(FakeRoot()) is True
    assert calls == [{"default": gui.ICON_PATH}]
