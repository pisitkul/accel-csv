import importlib.util
import re
import shutil
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
PACKAGING = ROOT / "packaging"
WORKFLOWS = ROOT / ".github" / "workflows"
EXPECTED_ICO_SIZES = {16, 24, 32, 48, 64, 128, 256}


def load_build_script():
    spec = importlib.util.spec_from_file_location("build_installer", ROOT / "scripts" / "build_installer.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_icon_assets_exist():
    for name in ("icon.ico", "icon.png", "icon.svg"):
        path = ASSETS / name
        assert path.is_file(), f"missing {path}"
        assert path.stat().st_size > 0


def test_icon_png_is_256_pixels():
    data = (ASSETS / "icon.png").read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (256, 256)


def test_icon_svg_is_svg_document():
    text = (ASSETS / "icon.svg").read_text(encoding="utf-8")
    assert "<svg" in text
    assert "viewBox=" in text


def test_icon_ico_contains_all_required_sizes():
    data = (ASSETS / "icon.ico").read_bytes()
    reserved, image_type, count = struct.unpack_from("<HHH", data, 0)
    assert reserved == 0
    assert image_type == 1
    assert count == len(EXPECTED_ICO_SIZES)

    sizes = set()
    for index in range(count):
        entry_offset = 6 + index * 16
        width, height, colors, res, planes, bpp, size, offset = struct.unpack_from("<BBBBHHII", data, entry_offset)
        assert colors == 0
        assert res == 0
        assert planes in (0, 1)
        assert bpp > 0
        assert offset + size <= len(data)
        width = 256 if width == 0 else width
        height = 256 if height == 0 else height
        assert width == height
        sizes.add(width)
    assert sizes == EXPECTED_ICO_SIZES


def test_gui_entry_point_calls_main():
    entry = (PACKAGING / "gui_entry.py").read_text(encoding="utf-8")
    assert "from trb_converter.gui import main" in entry
    assert "main()" in entry


def test_pyinstaller_spec_builds_windowed_onedir_with_icon():
    spec = (PACKAGING / "trb_converter.spec").read_text(encoding="utf-8")
    assert 'ROOT / "packaging" / "gui_entry.py"' in spec
    assert 'ROOT / "assets" / "icon.ico"' in spec
    assert 'name="TRBConverter"' in spec
    assert "console=False" in spec
    assert "exclude_binaries=True" in spec


def test_inno_setup_script_is_per_user_and_keeps_config():
    script = (PACKAGING / "installer.iss").read_text(encoding="utf-8")
    active_lines = [line.strip() for line in script.splitlines() if not line.lstrip().startswith(";")]
    active = "\n".join(active_lines)

    assert '#define AppName "TRB Converter"' in active
    assert '#define AppExeName "TRBConverter.exe"' in active
    assert "DefaultDirName={localappdata}\\Programs\\{#AppName}" in active
    assert "PrivilegesRequired=lowest" in active
    assert "OutputBaseFilename=TRBConverter-Setup-{#AppVersion}" in active
    assert "SetupIconFile={#AppIcon}" in active
    assert "UninstallDisplayIcon={app}\\{#AppExeName}" in active
    assert "Flags: ignoreversion recursesubdirs createallsubdirs" in active
    assert "[UninstallDelete]" not in active


def test_release_workflow_builds_and_publishes_installer():
    workflow = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
    assert '      - "v*"' in workflow
    assert "workflow_dispatch:" in workflow
    assert "runs-on: windows-latest" in workflow
    assert "requirements-build.txt" in workflow
    assert "innosetup" in workflow
    assert "build_installer.read_version()" in workflow
    assert "python scripts\\build_installer.py" in workflow
    assert "actions/upload-artifact@v4" in workflow
    assert "gh release create" in workflow
    assert "gh release upload" in workflow
    assert "contents: write" in workflow


def test_release_workflow_publishes_installer_to_cloudflare_r2():
    workflow = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
    tag_push = "if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')"
    steps = workflow.split("\n      - ")
    validate = next(step for step in steps if step.startswith("name: Validate tag matches package version"))
    publish = next(step for step in steps if step.startswith("name: Publish installer to Cloudflare R2"))

    assert "id: version" in validate
    assert tag_push in validate
    assert '"version=$version" | Out-File -FilePath $env:GITHUB_OUTPUT' in validate
    assert "-Append" in validate

    assert tag_push in publish
    assert "secrets.CLOUDFLARE_API_TOKEN" in publish
    assert "secrets.CLOUDFLARE_ACCOUNT_ID" in publish
    assert "vars.CLOUDFLARE_R2_BUCKET || 'accel-csv'" in publish
    assert "steps.version.outputs.version" in publish
    assert "npx --yes wrangler@4.175.0 r2 object put" in publish
    assert '--file "$installer"' in publish
    assert "--remote" in publish
    assert "--cache-control" in publish
    versioned_line = next(
        line for line in publish.splitlines() if "INSTALLER_VERSION.exe" in line and "CacheControl" in line
    )
    assert "public, max-age=31536000, immutable" in versioned_line
    latest_line = next(line for line in publish.splitlines() if "latest.exe" in line and "CacheControl" in line)
    assert "no-cache" in latest_line
    assert "exit $LASTEXITCODE" in publish
    assert "skipping R2 upload" in publish
    assert re.search(r"wrangler@\d+\.\d+\.\d+", publish)


def test_build_script_read_version_matches_package():
    import re

    from trb_converter import __version__

    build = load_build_script()
    assert build.read_version() == __version__
    assert re.fullmatch(r"\d+(?:\.\d+){1,3}", build.read_version())


def test_build_script_numeric_version_pads_to_four_parts():
    build = load_build_script()
    assert build.numeric_version("0.1.0") == "0.1.0.0"
    assert build.numeric_version("1.2.3.4") == "1.2.3.4"
    assert build.numeric_version("2.5") == "2.5.0.0"


def test_build_script_finds_iscc_from_standard_locations(tmp_path, monkeypatch):
    build = load_build_script()
    monkeypatch.delenv("ISCC_PATH", raising=False)
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    for name in ("PROGRAMFILES(X86)", "PROGRAMFILES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    expected = tmp_path / "Programs" / "Inno Setup 7" / "ISCC.exe"
    expected.parent.mkdir(parents=True)
    expected.write_bytes(b"stub")
    assert build.find_iscc() == expected


def test_build_script_prefers_iscc_path_env(tmp_path, monkeypatch):
    build = load_build_script()
    expected = tmp_path / "ISCC.exe"
    expected.write_bytes(b"stub")
    monkeypatch.setenv("ISCC_PATH", str(expected))
    assert build.find_iscc() == expected


def test_build_script_raises_when_iscc_missing(tmp_path, monkeypatch):
    build = load_build_script()
    monkeypatch.delenv("ISCC_PATH", raising=False)
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    for name in ("PROGRAMFILES(X86)", "PROGRAMFILES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    with pytest.raises(RuntimeError, match=r"ISCC\.exe not found"):
        build.find_iscc()
