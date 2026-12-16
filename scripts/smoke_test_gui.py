"""Launch the GUI (or a packaged exe), wait for its window, and close it.

Usage:
    python scripts/smoke_test_gui.py -- python -m trb_converter.gui
    python scripts/smoke_test_gui.py -- dist\\TRBConverter\\TRBConverter.exe

This is an optional release smoke test (not part of the PR gate). It uses only
the standard library and Windows APIs; it is not intended for non-Windows hosts.
"""

from __future__ import annotations

import argparse
import ctypes
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_WINDOW_TITLE = "PDF -> SKU x Serial CSV / XLSX"
WM_CLOSE = 0x0010
POLL_INTERVAL_SECONDS = 0.2

_USER32 = None
_WNDENUMPROC = None


class SmokeError(RuntimeError):
    """Raised when the smoke test cannot find or close the GUI window."""


def _load_user32():
    global _USER32, _WNDENUMPROC
    if _USER32 is not None:
        return _USER32, _WNDENUMPROC
    if sys.platform != "win32":
        raise SmokeError("window inspection is only supported on Windows")
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    wndenumproc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [wndenumproc, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    _USER32 = user32
    _WNDENUMPROC = wndenumproc
    return user32, wndenumproc


def list_process_windows(pid: int) -> list[tuple[int, str]]:
    """Return visible top-level windows owned by pid as (hwnd, title)."""
    from ctypes import wintypes

    user32, wndenumproc = _load_user32()
    windows: list[tuple[int, str]] = []

    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        window_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
        if window_pid.value != pid:
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        windows.append((int(hwnd), buffer.value))
        return True

    callback_ref = wndenumproc(callback)
    user32.EnumWindows(callback_ref, 0)
    return windows


def post_close(hwnd: int) -> bool:
    """Ask a top-level window to close via WM_CLOSE."""
    user32, _ = _load_user32()
    return bool(user32.PostMessageW(hwnd, WM_CLOSE, 0, 0))


def window_matches(title: str, expected: str) -> bool:
    """Return True when title contains expected, case-insensitively."""
    needle = expected.strip().casefold()
    return bool(title) and bool(needle) and needle in title.casefold()


def wait_for_window(proc, expected_title: str, timeout: float, *, list_windows=None, monotonic=None, sleep=None):
    """Poll until proc owns a visible window matching expected_title."""
    list_windows = list_windows or list_process_windows
    monotonic = monotonic or time.monotonic
    sleep = sleep or time.sleep
    deadline = monotonic() + timeout
    seen_titles: set[str] = set()
    while True:
        returncode = proc.poll()
        if returncode is not None:
            raise SmokeError(f"process exited with code {returncode} before a matching window appeared")
        for hwnd, title in list_windows(proc.pid):
            if window_matches(title, expected_title):
                return hwnd, title
            seen_titles.add(title)
        if monotonic() >= deadline:
            seen = ", ".join(repr(title) for title in sorted(seen_titles)) or "none"
            raise SmokeError(f"no window matching {expected_title!r} within {timeout:g}s (windows seen: {seen})")
        sleep(POLL_INTERVAL_SECONDS)


def close_window(proc, hwnd: int, close_timeout: float, *, post_message=None) -> int:
    """Send WM_CLOSE to hwnd and wait for proc to exit."""
    post_message = post_message or post_close
    if not post_message(hwnd):
        raise SmokeError("failed to request window close (PostMessage WM_CLOSE returned false)")
    try:
        return proc.wait(timeout=close_timeout)
    except subprocess.TimeoutExpired as exc:
        raise SmokeError(f"process did not exit within {close_timeout:g}s after WM_CLOSE") from exc


def terminate_process(proc) -> None:
    """Terminate proc if it is still alive, escalating to kill after a timeout."""
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def run_smoke(command: list[str], *, title: str, timeout: float, close_timeout: float, popen=None) -> int:
    """Launch command, verify its window appears, and confirm it closes cleanly."""
    if not command:
        raise SmokeError("no command given")
    popen = popen or subprocess.Popen
    try:
        proc = popen(command)
    except OSError as exc:
        raise SmokeError(f"failed to start {command[0]!r}: {exc}") from exc
    try:
        hwnd, found_title = wait_for_window(proc, title, timeout)
        print(f"found window {found_title!r} (pid {proc.pid})")
        returncode = close_window(proc, hwnd, close_timeout)
        if returncode != 0:
            raise SmokeError(f"process exited with code {returncode} after close")
        print(f"closed cleanly (exit code {returncode})")
        return 0
    finally:
        terminate_process(proc)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Open the GUI, wait for its window, close it, and fail on timeout.",
    )
    parser.add_argument("--title", default=DEFAULT_WINDOW_TITLE, help="substring of the expected window title")
    parser.add_argument("--timeout", type=float, default=30.0, help="seconds to wait for the window")
    parser.add_argument("--close-timeout", type=float, default=10.0, help="seconds to wait after requesting close")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="command to launch, usually after --")
    args = parser.parse_args(argv)
    command = list(args.command)
    if command[:1] == ["--"]:
        command = command[1:]
    if not command:
        parser.error("provide a command after --")
    if args.timeout <= 0 or args.close_timeout <= 0:
        parser.error("timeouts must be positive")
    if not args.title.strip():
        parser.error("--title must not be empty")
    args.command = command
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    command = list(args.command)
    # Resolve an exe path like dist\TRBConverter\TRBConverter.exe relative to the caller's cwd.
    exe_arg = command[0]
    if ("/" in exe_arg or "\\" in exe_arg) and Path(exe_arg).is_file():
        command[0] = str(Path(exe_arg).resolve())
    try:
        return run_smoke(
            command,
            title=args.title,
            timeout=args.timeout,
            close_timeout=args.close_timeout,
        )
    except SmokeError as exc:
        print(f"smoke test failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
