import csv
import io
import os
import subprocess
import sys

import pytest
from conftest import FIXTURES_PRESENT

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
FIXTURES = os.path.join(ROOT, "tests", "fixtures")

NEED_FIXTURES = pytest.mark.skipif(not FIXTURES_PRESENT, reason="PDF fixtures (TRB*.pdf) are kept local only")


def _run(*args, cwd=None, env_extra=None, module="accel_csv.cli"):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [SRC, env.get("PYTHONPATH")]))
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", module, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=cwd or ROOT,
    )


@NEED_FIXTURES
def test_cli_end_to_end(tmp_path):
    out = tmp_path / "accel.csv"
    res = _run("--input", FIXTURES, "--output", str(out), "--xlsx", "--long")
    assert res.returncode == 0, res.stdout + res.stderr
    assert "OK: 24 files parsed, 0 failed" in res.stdout
    assert "190 products, 1487 serials" in res.stdout

    assert out.exists()
    raw = out.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    assert rows
    assert len(rows[0]) == 190  # header = all product codes
    assert (tmp_path / "accel_long.csv").exists()
    assert (tmp_path / "accel.xlsx").exists()


def test_cli_no_matching_files(tmp_path):
    res = _run("--input", str(tmp_path), "--output", str(tmp_path / "out.csv"))
    assert res.returncode == 1
    assert "No TRB*.pdf files found" in res.stderr


def test_python_m_entry_point_runs_cli(tmp_path):
    res = _run("--input", str(tmp_path), "--output", str(tmp_path / "out.csv"), module="accel_csv")
    assert res.returncode == 1
    assert "No TRB*.pdf files found" in res.stderr


@NEED_FIXTURES
def test_cli_default_output_goes_to_downloads(tmp_path):
    dl = tmp_path / "Downloads"
    dl.mkdir()
    res = _run(
        "--input",
        FIXTURES,
        env_extra={"USERPROFILE": str(tmp_path), "HOME": str(tmp_path)},
    )
    assert res.returncode == 0, res.stdout + res.stderr
    found = sorted(dl.glob("accel_*.csv"))
    assert found, res.stdout
    assert "-> {}".format(found[0]) in res.stdout
    raw = found[0].read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
