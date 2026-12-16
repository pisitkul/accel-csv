import importlib.util
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"


def load_smoke_module():
    spec = importlib.util.spec_from_file_location("smoke_test_gui", ROOT / "scripts" / "smoke_test_gui.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeProc:
    def __init__(self, pid=42):
        self.pid = pid
        self.returncode = None
        self.terminated = False
        self.killed = False

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        del timeout
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = -15

    def kill(self):
        self.killed = True
        self.returncode = -9


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def test_parse_args_reads_command_after_separator():
    smoke = load_smoke_module()
    args = smoke.parse_args(["--", "python", "-m", "trb_converter.gui"])
    assert args.command == ["python", "-m", "trb_converter.gui"]
    assert args.title == smoke.DEFAULT_WINDOW_TITLE
    assert args.timeout == 30.0
    assert args.close_timeout == 10.0


def test_parse_args_keeps_options_that_belong_to_the_command():
    smoke = load_smoke_module()
    args = smoke.parse_args(["--timeout", "5", "--", "prog", "--flag"])
    assert args.timeout == 5.0
    assert args.command == ["prog", "--flag"]


def test_parse_args_rejects_missing_command():
    smoke = load_smoke_module()
    with pytest.raises(SystemExit) as excinfo:
        smoke.parse_args(["--"])
    assert excinfo.value.code == 2


def test_parse_args_rejects_non_positive_timeouts():
    smoke = load_smoke_module()
    with pytest.raises(SystemExit):
        smoke.parse_args(["--timeout", "0", "--", "python"])


def test_parse_args_rejects_empty_title():
    smoke = load_smoke_module()
    with pytest.raises(SystemExit):
        smoke.parse_args(["--title", "  ", "--", "python"])


def test_window_matches_is_case_insensitive_substring():
    smoke = load_smoke_module()
    title = "PDF -> SKU x Serial CSV / XLSX"
    assert smoke.window_matches(title, "sku x serial")
    assert smoke.window_matches(f"TRB Converter - {title}", title)
    assert not smoke.window_matches(title, "something else")
    assert not smoke.window_matches("", title)
    assert not smoke.window_matches(title, "  ")


def test_wait_for_window_returns_matching_handle():
    smoke = load_smoke_module()
    proc = FakeProc()
    title = "PDF -> SKU x Serial CSV / XLSX"
    windows = [(1, "Other window"), (2, title)]

    hwnd, found = smoke.wait_for_window(
        proc,
        title,
        1.0,
        list_windows=lambda _pid: windows,
        monotonic=lambda: 0.0,
        sleep=lambda _seconds: None,
    )

    assert proc.pid == 42
    assert (hwnd, found) == (2, title)


def test_wait_for_window_raises_when_process_exits_early():
    smoke = load_smoke_module()
    proc = FakeProc()
    proc.returncode = 3

    with pytest.raises(smoke.SmokeError, match="code 3"):
        smoke.wait_for_window(
            proc,
            "PDF",
            1.0,
            list_windows=lambda _pid: [],
            monotonic=lambda: 0.0,
            sleep=lambda _seconds: None,
        )


def test_wait_for_window_times_out_and_lists_seen_titles():
    smoke = load_smoke_module()
    proc = FakeProc()
    clock = FakeClock()

    with pytest.raises(smoke.SmokeError, match="Wrong title"):
        smoke.wait_for_window(
            proc,
            "PDF",
            0.25,
            list_windows=lambda _pid: [(1, "Wrong title")],
            monotonic=clock,
            sleep=clock.sleep,
        )


def test_close_window_posts_close_and_returns_exit_code():
    smoke = load_smoke_module()
    proc = FakeProc()
    proc.returncode = 0
    posted = []

    returncode = smoke.close_window(proc, 123, 1.0, post_message=lambda hwnd: posted.append(hwnd) or True)

    assert posted == [123]
    assert returncode == 0


def test_close_window_fails_when_post_message_fails():
    smoke = load_smoke_module()
    with pytest.raises(smoke.SmokeError, match="PostMessage"):
        smoke.close_window(FakeProc(), 123, 1.0, post_message=lambda _hwnd: False)


def test_close_window_raises_on_timeout():
    smoke = load_smoke_module()

    class TimeoutProc(FakeProc):
        def wait(self, timeout=None):
            raise subprocess.TimeoutExpired("cmd", timeout)

    with pytest.raises(smoke.SmokeError, match="did not exit"):
        smoke.close_window(TimeoutProc(), 123, 1.0, post_message=lambda _hwnd: True)


def test_run_smoke_closes_window_and_returns_zero(monkeypatch):
    smoke = load_smoke_module()
    proc = FakeProc()
    calls = []
    monkeypatch.setattr(smoke, "wait_for_window", lambda _proc, title, _timeout: (9, title))

    def fake_close(target, hwnd, timeout):
        calls.append((hwnd, timeout))
        target.returncode = 0
        return 0

    monkeypatch.setattr(smoke, "close_window", fake_close)

    result = smoke.run_smoke(
        ["python", "-m", "trb_converter.gui"],
        title="PDF",
        timeout=5.0,
        close_timeout=2.0,
        popen=lambda _command: proc,
    )

    assert result == 0
    assert calls == [(9, 2.0)]
    assert not proc.terminated


def test_run_smoke_reports_launch_errors():
    smoke = load_smoke_module()

    def fail_popen(_command):
        raise FileNotFoundError("missing binary")

    with pytest.raises(smoke.SmokeError, match="failed to start"):
        smoke.run_smoke(["missing.exe"], title="PDF", timeout=1.0, close_timeout=1.0, popen=fail_popen)


def test_run_smoke_fails_on_nonzero_exit_after_close(monkeypatch):
    smoke = load_smoke_module()
    proc = FakeProc()
    monkeypatch.setattr(smoke, "wait_for_window", lambda _proc, title, _timeout: (9, title))

    def fake_close(target, _hwnd, _timeout):
        target.returncode = 2
        return 2

    monkeypatch.setattr(smoke, "close_window", fake_close)

    with pytest.raises(smoke.SmokeError, match="code 2"):
        smoke.run_smoke(["python"], title="PDF", timeout=1.0, close_timeout=1.0, popen=lambda _command: proc)

    assert not proc.terminated


def test_main_reports_smoke_error_and_returns_one(monkeypatch, capsys):
    smoke = load_smoke_module()

    def fail_run(_command, **_kwargs):
        raise smoke.SmokeError("boom")

    monkeypatch.setattr(smoke, "run_smoke", fail_run)

    assert smoke.main(["--", "python"]) == 1
    assert "smoke test failed: boom" in capsys.readouterr().err


def test_default_title_matches_gui_window_title():
    smoke = load_smoke_module()
    gui_text = (ROOT / "src" / "trb_converter" / "gui.py").read_text(encoding="utf-8")
    match = re.search(r'root\.title\("([^"]+)"\)', gui_text)
    assert match is not None
    assert match.group(1) == smoke.DEFAULT_WINDOW_TITLE


def test_run_smoke_terminates_process_when_window_never_appears(monkeypatch):
    smoke = load_smoke_module()
    proc = FakeProc()

    def fail_wait(_proc, _title, _timeout):
        raise smoke.SmokeError("no window")

    monkeypatch.setattr(smoke, "wait_for_window", fail_wait)

    with pytest.raises(smoke.SmokeError, match="no window"):
        smoke.run_smoke(["python"], title="PDF", timeout=1.0, close_timeout=1.0, popen=lambda _command: proc)

    assert proc.terminated
    assert proc.returncode == -15


def test_terminate_process_escalates_to_kill():
    smoke = load_smoke_module()

    class StubbornProc(FakeProc):
        def wait(self, timeout=None):
            if not self.killed:
                raise subprocess.TimeoutExpired("cmd", timeout)
            return self.returncode

    proc = StubbornProc()

    smoke.terminate_process(proc)

    assert proc.terminated
    assert proc.killed
    assert proc.returncode == -9


def test_smoke_workflow_is_manual_only_and_exercises_source_and_installed_exe():
    workflow = (WORKFLOWS / "smoke.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch:" in workflow
    assert "pull_request:" not in workflow
    assert "\n  push:" not in workflow
    assert "runs-on: windows-latest" in workflow
    assert "python scripts\\smoke_test_gui.py" in workflow
    assert "--timeout 30 -- python -m trb_converter.gui" in workflow
    assert "--timeout 45 -- $exe" in workflow
    assert "TRBConverter.exe" in workflow
    assert "build_installer.py" in workflow
