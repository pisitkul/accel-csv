"""Build the PyInstaller payload and the per-user Inno Setup installer.

Usage: python scripts/build_installer.py
Requires: `pip install -r requirements-build.txt` and Inno Setup 6.3+ or 7 (ISCC.exe).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "packaging" / "trb_converter.spec"
ISS_PATH = ROOT / "packaging" / "installer.iss"
PAYLOAD_DIR = ROOT / "dist" / "TRBConverter"
INSTALLER_DIR = ROOT / "dist" / "installer"


def read_version() -> str:
    init_text = (ROOT / "src" / "trb_converter" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', init_text, re.MULTILINE)
    if not match:
        raise RuntimeError("could not read __version__ from src/trb_converter/__init__.py")
    version = match.group(1)
    if not re.fullmatch(r"\d+(?:\.\d+){1,3}", version):
        raise RuntimeError(f"version {version!r} is not numeric (expected x.y or x.y.z[.w])")
    return version


def numeric_version(version: str) -> str:
    parts = version.split(".")
    while len(parts) < 4:
        parts.append("0")
    return ".".join(parts)


def find_iscc() -> Path:
    env_path = os.environ.get("ISCC_PATH")
    candidates = []
    if env_path:
        candidates.append(Path(env_path))
    which = shutil.which("iscc")
    if which:
        candidates.append(Path(which))
    for base in (
        os.environ.get("PROGRAMFILES(X86)"),
        os.environ.get("PROGRAMFILES"),
        os.environ.get("LOCALAPPDATA"),
    ):
        if base:
            for folder in ("Inno Setup 6", "Inno Setup 7"):
                candidates.append(Path(base) / folder / "ISCC.exe")
                candidates.append(Path(base) / "Programs" / folder / "ISCC.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError(
        "ISCC.exe not found. Install Inno Setup 6.3+ or 7 (https://jrsoftware.org/isdl.php) "
        "or set ISCC_PATH to the ISCC.exe path."
    )


def build_payload() -> None:
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        str(SPEC_PATH),
    ]
    subprocess.run(cmd, cwd=ROOT, check=True)
    exe = PAYLOAD_DIR / "TRBConverter.exe"
    if not exe.is_file():
        raise RuntimeError(f"PyInstaller did not produce {exe}")


def build_installer(version: str) -> Path:
    iscc = find_iscc()
    INSTALLER_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(iscc),
        f"/DAppVersion={version}",
        f"/DNumericVersion={numeric_version(version)}",
        f"/DSourceDir={PAYLOAD_DIR}",
        f"/DOutputDir={INSTALLER_DIR}",
        str(ISS_PATH),
    ]
    subprocess.run(cmd, cwd=ROOT, check=True)
    installer = INSTALLER_DIR / f"TRBConverter-Setup-{version}.exe"
    if not installer.is_file():
        raise RuntimeError(f"Inno Setup did not produce {installer}")
    return installer


def main() -> int:
    version = read_version()
    print(f"TRB Converter version: {version}")
    build_payload()
    installer = build_installer(version)
    print(f"Installer created: {installer}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
