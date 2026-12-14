import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
REQUIREMENTS_FILES = ["requirements.txt", "requirements-dev.txt"]


@pytest.mark.parametrize("name", REQUIREMENTS_FILES)
def test_requirements_file_is_whitespace_clean(name):
    data = (ROOT / name).read_bytes()
    for number, line in enumerate(data.splitlines(), 1):
        content = line.rstrip(b"\r")
        assert content == content.rstrip(b" \t"), f"{name}:{number}: trailing whitespace"
    assert data.endswith(b"\n"), f"{name}: file must end with a newline"
