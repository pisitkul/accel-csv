"""Widget-level tests for the tkinter GUI (headless: window is withdrawn).

A single module-scoped Tk root is reused across tests to avoid the flaky
Tcl teardown that happens when many interpreters are created/destroyed in
quick succession on Windows. Skipped automatically when no Tk is available.
"""

import importlib.util
import json
import os
import runpy
import warnings
from pathlib import Path

import platformdirs
import pytest
from conftest import FIXTURES_PRESENT

from trb_converter import __version__, gui

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "TRB018326080800044-Tranfer.pdf")
TRB = "TRB018326070900302"


def _skip_without_openpyxl():
    if importlib.util.find_spec("openpyxl") is None:
        pytest.skip("openpyxl is not installed")


def _setup_root():
    # Create the single Tk instance for the whole module. On this Windows
    # build, creating a second Tk after destroying an earlier one fails with
    # "can't find init.tcl", so we keep one root alive for every test.
    try:
        root = gui.tk.Tk()
        root.withdraw()
        return root
    except Exception:
        return None


_ROOT = _setup_root()

pytestmark = pytest.mark.skipif(_ROOT is None, reason="Tk/display not available")


def _write_cfg(tmp_path, data):
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return str(cfg_path)


@pytest.fixture(scope="module")
def tk_root():
    yield _ROOT
    _ROOT.destroy()


def _fresh_children(root):
    for child in root.winfo_children():
        child.destroy()
    return root


@pytest.fixture
def app(tmp_path, monkeypatch, tk_root):
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {}))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    yield tk_root, instance
    _fresh_children(tk_root)


def _install_fake_parse(monkeypatch, fileset=None, warnings=None):
    calls = []

    def fake_parse_many(paths, progress=None):
        calls.append(list(paths))
        if progress is not None:
            progress(len(paths), len(paths), False)
        result = fileset if fileset is not None else {"fake.pdf": {"SKU-A": ["SN1", "SN2"]}}
        report = {
            "files_ok": len(paths),
            "files_failed": 0,
            "errors": [],
            "warnings": list(warnings or []),
        }
        return result, report

    monkeypatch.setattr(gui, "parse_many", fake_parse_many)
    return calls


def _install_fake_diagnose(monkeypatch, report=None, error=None):
    calls = []

    def fake_diagnose_many(paths, progress=None):
        calls.append(list(paths))
        if error is not None:
            raise error
        if progress is not None:
            progress(len(paths), len(paths), False)
        if report is not None:
            return report
        empty = {"count": 0, "in_range": 0, "x0_min": None, "x0_max": None, "samples": []}
        diagnostic = {
            "file": "fake.pdf",
            "pages": [
                {
                    "page": 1,
                    "word_count": 10,
                    "scanned": False,
                    "categories": {
                        "product_code": dict(empty),
                        "serial_marker": dict(empty),
                        "serial_token": dict(empty),
                    },
                    "products": 1,
                    "serials": 2,
                    "warnings": [],
                }
            ],
            "products": 1,
            "serials": 2,
            "warnings": [],
        }
        return {
            "diagnostics": [diagnostic],
            "files_ok": len(paths),
            "files_failed": 0,
            "pages": 1,
            "products": 1,
            "serials": 2,
            "warnings": ["fake.pdf: warn"],
            "errors": [("bad.pdf", "ไฟล์เสียหรืออ่านไม่ได้")],
        }

    monkeypatch.setattr(gui, "diagnose_many", fake_diagnose_many)
    return calls


def _run_generate(root, instance, timeout_ms=5_000):
    done = {}
    pump_id = None

    def watchdog():
        done["timeout"] = True
        root.quit()

    def pump():
        nonlocal pump_id
        if instance.busy:
            pump_id = root.after(20, pump)
        else:
            root.quit()

    root.after(0, instance.generate)
    pump_id = root.after(20, pump)
    watchdog_id = root.after(timeout_ms, watchdog)
    try:
        root.mainloop()
    finally:
        root.after_cancel(watchdog_id)
        if pump_id is not None:
            root.after_cancel(pump_id)
        root.withdraw()
    assert not done.get("timeout", False), "generate() did not finish in time"


def test_construction_zero_files_shows_count(app):
    root, instance = app
    root.update()
    assert instance.status.cget("text") == "0 ไฟล์"
    assert instance.listbox.size() == 0
    assert str(instance.go_btn.cget("state")) == "normal"


def test_window_title_shows_package_version(app):
    root, _instance = app
    assert root.title() == gui.WINDOW_TITLE
    assert root.title() == f"PDF -> SKU x Serial CSV / XLSX v{__version__}"


def test_construction_ignores_saved_last_files(tmp_path, monkeypatch, tk_root):
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {"last_files": [GOLDEN]}))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    tk_root.update()
    assert instance.status.cget("text") == "0 ไฟล์"
    assert instance.listbox.size() == 0


def test_fresh_config_starts_empty_and_both_radios_unselected(app):
    root, instance = app
    root.update()
    assert instance.out_dir_var.get() == ""
    assert instance.format_var.get() == ""
    assert instance.csv_radio.instate(["selected"]) is False
    assert instance.xlsx_radio.instate(["selected"]) is False


def test_output_dir_starts_empty_even_with_saved_config_path(tmp_path, monkeypatch, tk_root):
    saved = tmp_path / "saved"
    saved.mkdir()
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {"output_dir": str(saved)}))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    assert instance.out_dir_var.get() == ""


def test_output_dir_starts_empty_even_when_downloads_exists(tmp_path, monkeypatch, tk_root):
    (tmp_path / "dl").mkdir()
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {}))
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: str(tmp_path / "dl"))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    assert instance.out_dir_var.get() == ""


def test_old_config_keys_do_not_crash_and_start_empty(tmp_path, monkeypatch, tk_root):
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {"output": r"C:\old\out.csv", "xlsx": 1}))
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: str(tmp_path / "dl"))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    tk_root.update()
    assert instance.out_dir_var.get() == ""
    assert instance.format_var.get() == ""
    assert instance.csv_radio.instate(["selected"]) is False
    assert instance.xlsx_radio.instate(["selected"]) is False
    assert not hasattr(instance, "long_var")


def test_saved_format_is_restored_and_stale_long_key_is_ignored(tmp_path, monkeypatch, tk_root):
    folder = tmp_path / "out"
    folder.mkdir()
    cfg = {"output_dir": str(folder), "format": "xlsx", "long": 1}
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, cfg))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    tk_root.update()
    assert instance.out_dir_var.get() == ""
    assert instance.format_var.get() == "xlsx"
    assert instance.xlsx_radio.instate(["selected"]) is True
    assert instance.csv_radio.instate(["selected"]) is False
    assert not hasattr(instance, "long_var")


@pytest.mark.parametrize("fmt", ["csv", "xlsx"])
def test_saved_format_selects_only_matching_radio(tmp_path, monkeypatch, tk_root, fmt):
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {"format": fmt}))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    tk_root.update()
    assert instance.format_var.get() == fmt
    assert instance.csv_radio.instate(["selected"]) is (fmt == "csv")
    assert instance.xlsx_radio.instate(["selected"]) is (fmt == "xlsx")


def test_output_dir_entry_is_readonly_and_changes_only_via_dialog(tmp_path, app, monkeypatch):
    _root, instance = app
    chosen = tmp_path / "chosen"
    chosen.mkdir()
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **_kwargs: str(chosen))

    assert str(instance.out_dir_entry.cget("state")) == "readonly"
    initial = instance.out_dir_var.get()
    instance.out_dir_entry.insert(0, r"C:\typed")
    assert instance.out_dir_var.get() == initial

    instance.pick_output_dir()
    assert instance.out_dir_var.get() == str(chosen)
    assert instance.out_dir_entry.get() == str(chosen)


def test_pick_output_dir_entry_dir_takes_priority_over_saved_config(tmp_path, app, monkeypatch):
    _root, instance = app
    saved = tmp_path / "saved"
    saved.mkdir()
    Path(gui.CONFIG_PATH).write_text(json.dumps({"output_dir": str(saved)}), encoding="utf-8")
    current = tmp_path / "current"
    current.mkdir()
    instance.out_dir_var.set(str(current))
    seen = []
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **kwargs: seen.append(kwargs) or "")

    instance.pick_output_dir()

    assert seen[0]["initialdir"] == str(current)


def test_pick_output_dir_uses_saved_config_dir_when_entry_empty(tmp_path, app, monkeypatch):
    _root, instance = app
    saved = tmp_path / "saved"
    saved.mkdir()
    downloads = tmp_path / "dl"
    downloads.mkdir()
    Path(gui.CONFIG_PATH).write_text(json.dumps({"output_dir": str(saved)}), encoding="utf-8")
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: str(downloads))
    seen = []
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **kwargs: seen.append(kwargs) or str(tmp_path))

    instance.pick_output_dir()

    assert instance.out_dir_var.get() == str(tmp_path)
    assert seen[0]["initialdir"] == str(saved)


def test_pick_output_dir_uses_saved_config_dir_when_entry_missing(tmp_path, app, monkeypatch):
    _root, instance = app
    saved = tmp_path / "saved"
    saved.mkdir()
    Path(gui.CONFIG_PATH).write_text(json.dumps({"output_dir": str(saved)}), encoding="utf-8")
    instance.out_dir_var.set(str(tmp_path / "gone"))
    seen = []
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **kwargs: seen.append(kwargs) or str(tmp_path))

    instance.pick_output_dir()

    assert seen[0]["initialdir"] == str(saved)


@pytest.mark.parametrize("entry_kind", ["empty", "missing"])
def test_pick_output_dir_falls_back_to_downloads_when_saved_config_unusable(tmp_path, app, monkeypatch, entry_kind):
    _root, instance = app
    downloads = tmp_path / "dl"
    downloads.mkdir()
    Path(gui.CONFIG_PATH).write_text(json.dumps({"output_dir": str(tmp_path / "gone")}), encoding="utf-8")
    if entry_kind == "missing":
        instance.out_dir_var.set(str(tmp_path / "gone-entry"))
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: str(downloads))
    seen = []
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **kwargs: seen.append(kwargs) or str(tmp_path))

    instance.pick_output_dir()

    assert seen[0]["initialdir"] == str(downloads)


def test_pick_output_dir_omits_initialdir_when_nothing_usable(tmp_path, app, monkeypatch):
    _root, instance = app
    Path(gui.CONFIG_PATH).write_text(json.dumps({"output_dir": str(tmp_path / "gone")}), encoding="utf-8")
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: str(tmp_path / "missing-dl"))
    seen = []
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **kwargs: seen.append(kwargs) or str(tmp_path))

    instance.pick_output_dir()

    assert seen
    assert "initialdir" not in seen[0]
    assert instance.out_dir_var.get() == str(tmp_path)


def test_pick_output_dir_cancel_keeps_current_and_last_output(tmp_path, app, monkeypatch):
    _root, instance = app
    current = tmp_path / "current"
    current.mkdir()
    instance.out_dir_var.set(str(current))
    instance._last_output = str(current / "out.csv")
    seen = []

    def fake_dialog(**kwargs):
        seen.append(kwargs)
        return ""

    monkeypatch.setattr(gui.filedialog, "askdirectory", fake_dialog)
    instance.pick_output_dir()

    assert seen[0]["initialdir"] == str(current)
    assert instance.out_dir_var.get() == str(current)
    assert instance._last_output == str(current / "out.csv")


def test_pick_output_dir_same_folder_keeps_last_output(tmp_path, app, monkeypatch):
    _root, instance = app
    current = tmp_path / "current"
    current.mkdir()
    instance.out_dir_var.set(str(current))
    instance._last_output = str(current / "out.csv")
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **_kwargs: str(current))

    instance.pick_output_dir()

    assert instance.out_dir_var.get() == str(current)
    assert instance._last_output == str(current / "out.csv")


def test_pick_output_dir_clears_stale_last_output(tmp_path, app, monkeypatch):
    _root, instance = app
    instance._last_output = str(tmp_path / "old" / "old.csv")
    chosen = tmp_path / "new"
    chosen.mkdir()
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **_kwargs: str(chosen))
    instance.pick_output_dir()
    assert getattr(instance, "_last_output", None) is None


def test_set_files_dedups_and_updates_status(app):
    root, instance = app
    instance.set_files([GOLDEN, GOLDEN, os.path.join(os.path.dirname(GOLDEN), "TRB018326070900302-Tranfer.pdf")])
    root.update()
    assert instance.status.cget("text") == "2 ไฟล์"
    assert instance.listbox.size() == 2


def test_clear_files_resets(app):
    root, instance = app
    instance.set_files([GOLDEN])
    instance.clear_files()
    root.update()
    assert instance.status.cget("text") == "0 ไฟล์"
    assert instance.listbox.size() == 0


def test_pick_files_appends_and_dedups_selection(tmp_path, app, monkeypatch):
    root, instance = app
    first = str(tmp_path / "first.pdf")
    second = str(tmp_path / "second.pdf")
    instance.set_files([first])
    dialog_calls = []

    def fake_dialog(**kwargs):
        dialog_calls.append(kwargs)
        return (first, second)

    monkeypatch.setattr(gui.filedialog, "askopenfilenames", fake_dialog)
    instance.pick_files()
    root.update()

    assert dialog_calls
    assert dialog_calls[0]["title"] == "เลือกไฟล์ PDF"
    assert instance.pdf_paths == [first, second]
    assert instance.status.cget("text") == "2 ไฟล์"
    assert instance.listbox.size() == 2


def test_pick_files_cancel_keeps_existing(app, monkeypatch):
    root, instance = app
    instance.set_files(["keep.pdf"])
    monkeypatch.setattr(gui.filedialog, "askopenfilenames", lambda **_kwargs: ())
    instance.pick_files()
    root.update()

    assert instance.pdf_paths == ["keep.pdf"]
    assert instance.status.cget("text") == "1 ไฟล์"


def test_pick_folder_appends_scanned_pdfs(tmp_path, app, monkeypatch):
    root, instance = app
    folder = tmp_path / "folder"
    folder.mkdir()
    scanned = [str(folder / "TRB002.pdf"), str(folder / "TRB001.pdf")]
    instance.set_files(["keep.pdf"])
    seen = []

    def fake_scan(path):
        seen.append(path)
        return list(scanned)

    monkeypatch.setattr(gui, "scan_pdf_files", fake_scan)
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **_kwargs: str(folder))
    instance.pick_folder()
    root.update()

    assert seen == [str(folder)]
    assert instance.pdf_paths == ["keep.pdf", *scanned]
    assert instance.status.cget("text") == "3 ไฟล์"
    assert instance.listbox.size() == 3


def test_pick_folder_cancel_skips_scan_and_keeps_existing(app, monkeypatch):
    root, instance = app
    instance.set_files(["keep.pdf"])
    scanned = []
    monkeypatch.setattr(gui, "scan_pdf_files", lambda path: scanned.append(path) or [])
    monkeypatch.setattr(gui.filedialog, "askdirectory", lambda **_kwargs: "")
    instance.pick_folder()
    root.update()

    assert scanned == []
    assert instance.pdf_paths == ["keep.pdf"]
    assert instance.status.cget("text") == "1 ไฟล์"


def test_generate_while_busy_returns_without_starting_or_changing_state(tmp_path, app, monkeypatch):
    _root, instance = app
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")
    status_before = instance.status.cget("text")
    log_before = instance.log.get("1.0", "end-1c")
    progress_before = instance.progress.cget("value")
    instance.busy = True

    parse_calls = _install_fake_parse(monkeypatch)
    warnings = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))
    monkeypatch.setattr(gui, "save_config", lambda *_a, **_k: pytest.fail("must not save config while busy"))

    def unexpected_thread(*_args, **_kwargs):
        pytest.fail("generate() must not start a worker thread while busy")

    monkeypatch.setattr(gui.threading, "Thread", unexpected_thread)

    instance.generate()

    assert instance.busy is True
    assert str(instance.go_btn.cget("state")) == "normal"
    assert instance.status.cget("text") == status_before
    assert instance.log.get("1.0", "end-1c") == log_before
    assert instance.progress.cget("value") == progress_before
    assert warnings == []
    assert parse_calls == []
    assert json.loads(Path(gui.CONFIG_PATH).read_text(encoding="utf-8")) == {}


def test_generate_without_files_shows_warning(app, monkeypatch):
    root, instance = app
    calls = []
    parse_calls = _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: calls.append(a))
    instance.generate()
    root.update()
    assert calls, "showwarning was not invoked"
    assert parse_calls == []
    assert instance.busy is False


def test_generate_without_format_warns_and_does_not_parse(tmp_path, app, monkeypatch):
    _root, instance = app
    warnings = []
    parse_calls = _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(tmp_path))
    instance.format_var.set("")
    instance.generate()
    assert warnings
    assert warnings[0][0] == "ยังไม่ได้เลือกรูปแบบ"
    assert parse_calls == []
    assert instance.busy is False


def test_generate_without_output_dir_warns_and_does_not_parse_or_start_thread(app, monkeypatch):
    _root, instance = app
    warnings = []
    parse_calls = _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))
    monkeypatch.setattr(gui, "save_config", lambda *_a, **_k: pytest.fail("must not save config"))
    monkeypatch.setattr(gui.threading, "Thread", lambda *_a, **_k: pytest.fail("must not start a thread"))
    instance.set_files(["fake.pdf"])
    instance.format_var.set("csv")
    assert instance.out_dir_var.get() == ""
    instance.generate()
    assert warnings
    assert warnings[0][0] == "ยังไม่ได้เลือกโฟลเดอร์ปลายทาง"
    assert "กรุณากดปุ่ม ... เพื่อเลือกโฟลเดอร์ปลายทางก่อน" in warnings[0][1]
    assert parse_calls == []
    assert instance.busy is False


def test_generate_missing_output_dir_warns_and_does_not_parse(tmp_path, app, monkeypatch):
    _root, instance = app
    warnings = []
    parse_calls = _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))
    instance.set_files(["fake.pdf"])
    instance.format_var.set("csv")
    instance.out_dir_var.set(str(tmp_path / "nope"))
    instance.generate()
    assert warnings
    assert warnings[0][0] == "ไม่พบโฟลเดอร์"
    assert parse_calls == []
    assert instance.busy is False


def test_generate_diagnostic_mode_skips_validation_writes_and_config(tmp_path, app, monkeypatch):
    root, instance = app
    diag_calls = _install_fake_diagnose(monkeypatch)
    parse_calls = _install_fake_parse(monkeypatch)

    def fail_extract(_path):
        raise AssertionError("diagnostic mode must not extract TRB")

    monkeypatch.setattr(gui, "extract_trb", fail_extract)
    warnings = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))
    instance.set_files(["fake.pdf"])
    instance.diag_var.set(True)
    instance.out_dir_var.set(str(tmp_path / "missing"))
    instance.format_var.set("")

    _run_generate(root, instance)

    assert diag_calls == [["fake.pdf"]]
    assert parse_calls == []
    assert warnings == []
    assert instance.status.cget("text") == "วินิจฉัยเสร็จสิ้น"
    assert str(instance.go_btn.cget("state")) == "normal"
    assert getattr(instance, "_last_output", None) is None
    assert not (tmp_path / "missing").exists()
    log = instance.log.get("1.0", "end")
    assert "โหมดวินิจฉัย (dry-run) — ไม่เขียนไฟล์" in log
    assert "  DIAG สรุป: ไฟล์ทั้งหมด 1 (สำเร็จ 1, ล้มเหลว 0), หน้า 1, products 1, serials 2, warnings 1, errors 1" in log
    assert "  DIAG fake.pdf: หน้า 1:" in log
    assert "  WARN fake.pdf: warn" in log
    assert "  ERR bad.pdf: ไฟล์เสียหรืออ่านไม่ได้" in log
    saved = json.loads(Path(gui.CONFIG_PATH).read_text(encoding="utf-8"))
    assert saved == {}


def test_generate_diagnostic_mode_worker_error_shows_error_state(app, monkeypatch):
    root, instance = app
    _install_fake_diagnose(monkeypatch, error=RuntimeError("diag boom"))
    parse_calls = _install_fake_parse(monkeypatch)
    instance.set_files(["fake.pdf"])
    instance.diag_var.set(True)

    _run_generate(root, instance)

    assert parse_calls == []
    assert instance.status.cget("text") == "เกิดข้อผิดพลาด"
    assert str(instance.go_btn.cget("state")) == "normal"
    assert getattr(instance, "_last_output", None) is None
    assert "diag boom" in instance.log.get("1.0", "end")


def test_generate_csv_only_and_saves_config(tmp_path, app, monkeypatch):
    root, instance = app
    parse_calls = _install_fake_parse(monkeypatch, warnings=["parse warning"])
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    assert parse_calls == [["fake.pdf"]]
    files = sorted(p.name for p in out_dir.iterdir())
    assert files == [f"{TRB}.csv"]
    expected = str(out_dir / f"{TRB}.csv")
    assert "SKU-A" in Path(expected).read_text(encoding="utf-8-sig")
    assert instance._last_output == expected
    assert instance.status.cget("text") == "สำเร็จ"
    log = instance.log.get("1.0", "end")
    assert expected in log
    assert "WARN parse warning" in log
    saved = json.loads(Path(gui.CONFIG_PATH).read_text(encoding="utf-8"))
    assert saved["output_dir"] == str(out_dir)
    assert saved["format"] == "csv"
    assert "long" not in saved


def test_generate_warns_when_config_save_fails_and_still_generates(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    blocker = tmp_path / "blocked"
    blocker.write_text("not a directory", encoding="utf-8")
    blocked_cfg = str(blocker / "gui_config.json")
    monkeypatch.setattr(gui, "CONFIG_PATH", blocked_cfg)
    detail_errors = []
    assert gui.save_config({"format": "csv"}, on_error=detail_errors.append) is False
    raw_detail = detail_errors[0]
    warnings = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    files = sorted(p.name for p in out_dir.iterdir())
    assert files == [f"{TRB}.csv"]
    assert instance.status.cget("text") == "สำเร็จ"
    assert warnings, "config save failure must show a warning popup"
    popup_text = "\n".join(str(arg) for arg in warnings[0])
    assert raw_detail in popup_text
    log = instance.log.get("1.0", "end")
    assert "  WARN บันทึก config ไม่สำเร็จ" in log
    assert raw_detail in log


def test_generate_warns_on_every_failed_config_save(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    blocker = tmp_path / "blocked"
    blocker.write_text("not a directory", encoding="utf-8")
    monkeypatch.setattr(gui, "CONFIG_PATH", str(blocker / "gui_config.json"))
    warnings = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)
    _run_generate(root, instance)

    assert len(warnings) == 2
    log = instance.log.get("1.0", "end")
    assert log.count("  WARN บันทึก config ไม่สำเร็จ") == 1
    files = sorted(p.name for p in out_dir.iterdir())
    assert files == [f"{TRB}(1).csv", f"{TRB}.csv"]


def test_generate_drops_stale_long_key_from_saved_config(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    Path(gui.CONFIG_PATH).write_text(json.dumps({"format": "csv", "long": 1}), encoding="utf-8")
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    saved = json.loads(Path(gui.CONFIG_PATH).read_text(encoding="utf-8"))
    assert "long" not in saved
    assert saved == {"format": "csv", "output_dir": str(out_dir)}


def test_generate_xlsx_only(tmp_path, app, monkeypatch):
    _skip_without_openpyxl()
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("xlsx")

    _run_generate(root, instance)

    files = sorted(p.name for p in out_dir.iterdir())
    assert files == [f"{TRB}.xlsx"]
    from openpyxl import load_workbook

    wb = load_workbook(str(out_dir / f"{TRB}.xlsx"))
    assert wb.sheetnames == ["Matrix"]


def test_generate_xlsx_existing_increments_and_writes_matrix_only(tmp_path, app, monkeypatch):
    _skip_without_openpyxl()
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    existing = out_dir / f"{TRB}.xlsx"
    existing.write_text("old", encoding="utf-8")
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("xlsx")

    _run_generate(root, instance)

    files = {p.name for p in out_dir.iterdir()}
    assert files == {f"{TRB}.xlsx", f"{TRB}(1).xlsx"}
    assert existing.read_text(encoding="utf-8") == "old"
    from openpyxl import load_workbook

    wb = load_workbook(str(out_dir / f"{TRB}(1).xlsx"))
    assert wb.sheetnames == ["Matrix"]
    assert instance._last_output == str(out_dir / f"{TRB}(1).xlsx")


def test_generate_never_overwrites_existing_csv(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    existing_main = out_dir / f"{TRB}.csv"
    existing_main.write_text("old-main", encoding="utf-8")
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *_a, **_k: pytest.fail("must not ask to overwrite"))
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    files = {p.name for p in out_dir.iterdir()}
    assert files == {f"{TRB}.csv", f"{TRB}(1).csv"}
    assert existing_main.read_text(encoding="utf-8") == "old-main"
    assert instance._last_output == str(out_dir / f"{TRB}(1).csv")


def test_generate_multiple_trb_names_file_and_logs_warning(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)
    trbs = {
        "b.pdf": "TRB018326071700025",
        "a.pdf": "TRB018326071600011",
    }
    monkeypatch.setattr(gui, "extract_trb", lambda path: trbs[path])
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["b.pdf", "a.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    expected_name = "merged_TRB018326071600011_TRB018326071700025.csv"
    files = sorted(p.name for p in out_dir.iterdir())
    assert files == [expected_name]
    assert instance._last_output == str(out_dir / expected_name)
    log = instance.log.get("1.0", "end")
    assert "WARN" in log
    assert "หลายเลข" in log


def test_generate_missing_trb_falls_back_and_logs_warning(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: None)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["a.pdf", "b.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    files = sorted(p.name for p in out_dir.iterdir())
    assert files == ["merged_2files.csv"]
    log = instance.log.get("1.0", "end")
    assert "a.pdf" in log
    assert "b.pdf" in log


def test_generate_csv_invokes_only_write_csv(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    calls = []

    def record_csv(headers, rows, path):
        calls.append(("csv", headers, rows, path))

    def unexpected_xlsx(*_args, **_kwargs):
        pytest.fail("write_xlsx must not be called for CSV output")

    monkeypatch.setattr(gui, "write_csv", record_csv)
    monkeypatch.setattr(gui, "write_xlsx", unexpected_xlsx)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    main_path = str(out_dir / f"{TRB}.csv")
    assert calls == [("csv", ["SKU-A"], [["SN1"], ["SN2"]], main_path)]
    assert list(out_dir.iterdir()) == []
    assert instance._last_output == main_path


def test_generate_xlsx_invokes_only_write_xlsx(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    calls = []

    def record_xlsx(merged, path):
        calls.append((dict(merged), path))

    def unexpected_csv(*_args, **_kwargs):
        pytest.fail("CSV writer must not be called for XLSX output")

    monkeypatch.setattr(gui, "write_csv", unexpected_csv)
    monkeypatch.setattr(gui, "write_xlsx", record_xlsx)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("xlsx")

    _run_generate(root, instance)

    expected_path = str(out_dir / f"{TRB}.xlsx")
    assert calls == [({"SKU-A": ["SN1", "SN2"]}, expected_path)]
    assert list(out_dir.iterdir()) == []
    assert instance._last_output == expected_path


def test_generate_all_files_failed_shows_readable_error_and_writes_nothing(tmp_path, app, monkeypatch):
    root, instance = app

    def fake_parse_many(paths, progress=None):  # noqa: ARG001
        return {}, {
            "files_ok": 0,
            "files_failed": len(paths),
            "errors": [(os.path.basename(p), "ไฟล์เสียหรืออ่านไม่ได้") for p in paths],
            "warnings": [],
        }

    monkeypatch.setattr(gui, "parse_many", fake_parse_many)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["bad.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    assert instance.status.cget("text") == "เกิดข้อผิดพลาด"
    log = instance.log.get("1.0", "end")
    assert "ERR bad.pdf: ไฟล์เสียหรืออ่านไม่ได้" in log
    assert list(out_dir.iterdir()) == []


def test_generate_partial_failure_still_writes_merged_output(tmp_path, app, monkeypatch):
    root, instance = app

    def fake_parse_many(paths, progress=None):  # noqa: ARG001
        return {"good.pdf": {"SKU-A": ["SN1"]}}, {
            "files_ok": 1,
            "files_failed": len(paths) - 1,
            "errors": [(os.path.basename(p), "ไฟล์ถูกเข้ารหัสหรือต้องรหัสผ่าน") for p in paths if p != "good.pdf"],
            "warnings": [],
        }

    monkeypatch.setattr(gui, "parse_many", fake_parse_many)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["good.pdf", "bad.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    assert instance.status.cget("text") == "สำเร็จ"
    files = sorted(p.name for p in out_dir.iterdir())
    assert files == [f"{TRB}.csv"]
    log = instance.log.get("1.0", "end")
    assert "ERR bad.pdf: ไฟล์ถูกเข้ารหัสหรือต้องรหัสผ่าน" in log


def test_generate_parse_error_reports_state_and_keeps_open_usable(tmp_path, app, monkeypatch):
    root, instance = app

    def failing_parse(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(gui, "parse_many", failing_parse)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")
    opened = []
    monkeypatch.setattr(gui.os, "startfile", lambda path: opened.append(path))

    _run_generate(root, instance)

    assert instance.status.cget("text") == "เกิดข้อผิดพลาด"
    assert str(instance.go_btn.cget("state")) == "normal"
    assert str(instance.open_btn.cget("state")) == "normal"
    assert getattr(instance, "_last_output", None) is None
    assert "boom" in instance.log.get("1.0", "end")
    assert list(out_dir.iterdir()) == []
    instance.open_output_dir()
    assert opened == [str(out_dir)]


def test_generate_reports_progress_per_file(tmp_path, app, monkeypatch):
    root, instance = app
    files = ["a.pdf", "b.pdf", "c.pdf"]

    def fake_parse(paths_arg, progress=None):
        assert list(paths_arg) == files
        for done in range(1, len(paths_arg) + 1):
            progress(done, len(paths_arg), False)
        return {"a.pdf": {"SKU-A": ["SN1"]}}, {
            "files_ok": len(paths_arg),
            "files_failed": 0,
            "errors": [],
            "warnings": [],
        }

    monkeypatch.setattr(gui, "parse_many", fake_parse)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    updates = []
    original_config = instance.progress.config

    def record_config(*args, **kwargs):
        updates.append(dict(kwargs))
        return original_config(*args, **kwargs)

    monkeypatch.setattr(instance.progress, "config", record_config)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(files)
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    assert updates[0] == {"value": 0, "maximum": len(files)}
    values = [update["value"] for update in updates if "value" in update]
    # Worker queues each progress tick in order before _done resets to 0.
    assert values == [0, 1, 2, 3, 0]
    assert instance.status.cget("text") == "สำเร็จ"


def test_generate_uses_second_collision_suffix(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)
    monkeypatch.setattr(gui, "extract_trb", lambda _path: TRB)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    base_csv = out_dir / f"{TRB}.csv"
    one_csv = out_dir / f"{TRB}(1).csv"
    base_csv.write_text("old-0", encoding="utf-8")
    one_csv.write_text("old-1", encoding="utf-8")
    instance.set_files(["fake.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    files = {p.name for p in out_dir.iterdir()}
    assert files == {f"{TRB}.csv", f"{TRB}(1).csv", f"{TRB}(2).csv"}
    assert base_csv.read_text(encoding="utf-8") == "old-0"
    assert one_csv.read_text(encoding="utf-8") == "old-1"
    assert instance._last_output == str(out_dir / f"{TRB}(2).csv")


def test_generate_extract_trb_failure_falls_back_to_pdf_name(tmp_path, app, monkeypatch):
    root, instance = app
    _install_fake_parse(monkeypatch)

    def failing_extract(_path):
        raise OSError("unreadable")

    monkeypatch.setattr(gui, "extract_trb", failing_extract)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    instance.set_files(["TRB001-Tranfer.pdf"])
    instance.out_dir_var.set(str(out_dir))
    instance.format_var.set("csv")

    _run_generate(root, instance)

    expected = str(out_dir / "TRB001-Tranfer.csv")
    assert sorted(p.name for p in out_dir.iterdir()) == ["TRB001-Tranfer.csv"]
    assert instance._last_output == expected
    log = instance.log.get("1.0", "end")
    assert "ไม่พบเลข TRB" in log
    assert "TRB001-Tranfer.pdf" in log


@pytest.mark.skipif(not FIXTURES_PRESENT, reason="PDF fixtures (TRB*.pdf) are kept local only")
def test_generate_end_to_end_writes_csv(app, tmp_path):
    root, instance = app
    instance.set_files([GOLDEN])
    instance.out_dir_var.set(str(tmp_path))
    instance.format_var.set("csv")

    _run_generate(root, instance, timeout_ms=90_000)

    expected = str(tmp_path / "TRB018326080800044.csv")
    assert os.path.exists(expected)
    assert instance.status.cget("text") == "สำเร็จ"
    assert str(instance.open_btn.cget("state")) == "normal"
    assert instance._last_output == expected
    assert "เสร็จสิ้น" in instance.log.get("1.0", "end")


def test_done_with_error_updates_state(app):
    root, instance = app
    instance._done_with_error("boom")
    root.update()
    assert instance.status.cget("text") == "เกิดข้อผิดพลาด"
    assert str(instance.go_btn.cget("state")) == "normal"
    assert str(instance.open_btn.cget("state")) == "normal"
    assert "boom" in instance.log.get("1.0", "end")


def test_open_output_dir_uses_last_output(tmp_path, app, monkeypatch):
    _root, instance = app
    folder = tmp_path / "sub"
    folder.mkdir()
    instance._last_output = str(folder / "out.csv")
    calls = []
    monkeypatch.setattr(gui.os, "startfile", lambda p: calls.append(p))
    instance.open_output_dir()
    assert calls == [str(folder)]


def test_open_output_dir_uses_output_dir_before_any_run(tmp_path, app, monkeypatch):
    _root, instance = app
    folder = tmp_path / "chosen"
    folder.mkdir()
    instance.out_dir_var.set(str(folder))
    calls = []
    monkeypatch.setattr(gui.os, "startfile", lambda p: calls.append(p))
    instance.open_output_dir()
    assert calls == [str(folder)]


def test_open_output_dir_falls_back_to_downloads(tmp_path, app, monkeypatch):
    _root, instance = app
    downloads = tmp_path / "dl"
    downloads.mkdir()
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: str(downloads))
    instance.out_dir_var.set("")
    calls = []
    monkeypatch.setattr(gui.os, "startfile", lambda p: calls.append(p))
    instance.open_output_dir()
    assert calls == [str(downloads)]
    assert calls != [os.getcwd()]


def test_open_output_dir_warns_when_folder_missing(tmp_path, app, monkeypatch):
    _root, instance = app
    instance.out_dir_var.set(str(tmp_path / "nope"))
    warnings = []
    started = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))
    monkeypatch.setattr(gui.os, "startfile", lambda p: started.append(p))
    instance.open_output_dir()
    assert warnings, "missing folder should be reported to the user"
    assert started == []


def test_open_output_dir_reports_startfile_failure(tmp_path, app, monkeypatch):
    _root, instance = app
    folder = tmp_path / "out"
    folder.mkdir()
    instance.out_dir_var.set(str(folder))
    warnings = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))

    def boom(_path):
        raise OSError("no handler")

    monkeypatch.setattr(gui.os, "startfile", boom)
    instance.open_output_dir()
    assert warnings, "open failure must not be swallowed"


def test_open_button_enabled_at_startup(app):
    _root, instance = app
    assert str(instance.open_btn.cget("state")) == "normal"


def test_main_starts_without_error(tmp_path, monkeypatch, tk_root):
    """Regression test: App(...) used to raise AttributeError at startup."""
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {}))
    _fresh_children(tk_root)
    monkeypatch.setattr(gui.tk.Tk, "mainloop", lambda _self: None)

    def factory():
        return tk_root

    monkeypatch.setattr(gui.tk, "Tk", factory)
    gui.main()  # App(tk_root) + mainloop(no-op) side; must not raise
    assert tk_root is not None  # main() reached the mainloop without raising


def test_running_module_as_main_calls_main(tmp_path, monkeypatch, tk_root):
    mainloop_calls = []
    monkeypatch.setattr(platformdirs, "user_config_dir", lambda *_args, **_kwargs: str(tmp_path / "config"))
    monkeypatch.setattr(gui.tk.Tk, "mainloop", lambda _self: mainloop_calls.append("mainloop"))
    monkeypatch.setattr(gui.tk, "Tk", lambda: tk_root)
    _fresh_children(tk_root)

    with warnings.catch_warnings():
        # runpy warns because trb_converter.gui is already imported by this test module.
        warnings.simplefilter("ignore", RuntimeWarning)
        runpy.run_module("trb_converter.gui", run_name="__main__")

    assert mainloop_calls == ["mainloop"]
    _fresh_children(tk_root)
