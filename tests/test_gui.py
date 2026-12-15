"""Widget-level tests for the tkinter GUI (headless: window is withdrawn).

A single module-scoped Tk root is reused across tests to avoid the flaky
Tcl teardown that happens when many interpreters are created/destroyed in
quick succession on Windows. Skipped automatically when no Tk is available.
"""

import json
import os

import pytest
from conftest import FIXTURES_PRESENT

from accel_csv import gui

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "TRB018326080800044-Tranfer.pdf")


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


def test_construction_zero_files_shows_count(app):
    root, instance = app
    root.update()
    assert instance.status.cget("text") == "0 ไฟล์"
    assert instance.listbox.size() == 0
    assert str(instance.go_btn.cget("state")) == "normal"


def test_construction_ignores_saved_last_files(tmp_path, monkeypatch, tk_root):
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {"last_files": [GOLDEN]}))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    tk_root.update()
    assert instance.status.cget("text") == "0 ไฟล์"
    assert instance.listbox.size() == 0


def test_default_output_uses_saved_config_path(tmp_path, monkeypatch, tk_root):
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {"output": str(tmp_path / "saved.csv")}))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    assert instance.out_var.get() == str(tmp_path / "saved.csv")


def test_default_output_falls_back_to_downloads(tmp_path, monkeypatch, tk_root):
    monkeypatch.setattr(gui, "CONFIG_PATH", _write_cfg(tmp_path, {}))
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: str(tmp_path / "dl"))
    _fresh_children(tk_root)
    instance = gui.App(tk_root)
    out = instance.out_var.get()
    assert os.path.dirname(out) == str(tmp_path / "dl")
    assert os.path.basename(out).startswith("accel_")
    assert out.endswith(".csv")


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


def test_generate_without_files_shows_warning(app, monkeypatch):
    root, instance = app
    calls = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: calls.append(a))
    instance.generate()
    root.update()
    assert calls, "showwarning was not invoked"
    assert instance.busy is False


def test_generate_existing_output_askyesno_false_aborts(app, tmp_path, monkeypatch):
    root, instance = app
    out = str(tmp_path / "existing.csv")
    with open(out, "w", encoding="utf-8") as handle:
        handle.write("old")
    instance.out_var.set(out)
    instance.set_files([GOLDEN])
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *_a, **_k: False)
    instance.generate()
    root.update()
    assert instance.busy is False
    with open(out, encoding="utf-8") as handle:
        assert handle.read() == "old"


@pytest.mark.skipif(not FIXTURES_PRESENT, reason="PDF fixtures (TRB*.pdf) are kept local only")
def test_generate_end_to_end_writes_csv(app, tmp_path):
    root, instance = app
    out = str(tmp_path / "out.csv")
    instance.out_var.set(out)
    instance.set_files([GOLDEN])
    done = {}

    def watchdog():
        done["timeout"] = True
        root.quit()

    def pump():
        if instance.busy:
            root.after(50, pump)
        else:
            root.quit()

    root.after(0, instance.generate)
    root.after(50, pump)
    root.after(90_000, watchdog)
    root.mainloop()
    root.withdraw()

    assert not done.get("timeout", False)
    assert not instance.busy
    assert os.path.exists(out)
    assert instance.status.cget("text") == "สำเร็จ"
    assert str(instance.open_btn.cget("state")) == "normal"
    assert instance._last_output == out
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


def test_open_output_dir_uses_output_entry_before_any_run(tmp_path, app, monkeypatch):
    """Regression: the button used to fall back to the project cwd."""
    _root, instance = app
    folder = tmp_path / "chosen"
    folder.mkdir()
    instance.out_var.set(str(folder / "out.csv"))
    calls = []
    monkeypatch.setattr(gui.os, "startfile", lambda p: calls.append(p))
    instance.open_output_dir()
    assert calls == [str(folder)]


def test_open_output_dir_falls_back_to_downloads(tmp_path, app, monkeypatch):
    _root, instance = app
    downloads = tmp_path / "dl"
    downloads.mkdir()
    monkeypatch.setattr(gui, "get_downloads_dir", lambda: str(downloads))
    instance.out_var.set("")
    calls = []
    monkeypatch.setattr(gui.os, "startfile", lambda p: calls.append(p))
    instance.open_output_dir()
    assert calls == [str(downloads)]
    assert calls != [os.getcwd()]


def test_open_output_dir_warns_when_folder_missing(tmp_path, app, monkeypatch):
    _root, instance = app
    instance.out_var.set(str(tmp_path / "nope" / "out.csv"))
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
    instance.out_var.set(str(folder / "out.csv"))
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


def test_editing_output_path_clears_stale_last_output(tmp_path, app):
    _root, instance = app
    instance._last_output = str(tmp_path / "old" / "old.csv")
    instance.out_var.set(str(tmp_path / "new" / "new.csv"))
    assert getattr(instance, "_last_output", None) is None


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
