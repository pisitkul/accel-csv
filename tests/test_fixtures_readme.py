import pathlib
import re

from test_integration import BASELINE

README = pathlib.Path(__file__).resolve().parent / "fixtures" / "README.md"

# Rows of the 24-file baseline table: | 1 | `TRB....pdf` | 31 | 135 |
BASELINE_ROW_RE = re.compile(
    r"^\|\s*\d+\s*\|\s*`([^`]+\.pdf)`\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*$",
    re.MULTILINE,
)


def _readme_baseline():
    return [
        (match.group(1), int(match.group(2)), int(match.group(3)))
        for match in BASELINE_ROW_RE.finditer(README.read_text(encoding="utf-8"))
    ]


def _describe(row):
    if row is None:
        return "missing row"
    filename, products, serials = row
    return f"file={filename!r} products={products} serials={serials}"


def test_fixtures_readme_matches_baseline():
    rows = _readme_baseline()
    problems = []
    if len(rows) != len(BASELINE):
        problems.append(f"row count: expected {len(BASELINE)} (BASELINE), found {len(rows)} (README)")

    for row_number in range(1, max(len(rows), len(BASELINE)) + 1):
        readme_row = rows[row_number - 1] if row_number <= len(rows) else None
        baseline_row = BASELINE[row_number - 1] if row_number <= len(BASELINE) else None
        if readme_row != baseline_row:
            problems.append(
                f"row {row_number}: expected (BASELINE) {_describe(baseline_row)}; "
                f"found (README) {_describe(readme_row)}"
            )

    assert not problems, (
        "tests/fixtures/README.md baseline drifted from tests/test_integration.py BASELINE:\n" + "\n".join(problems)
    )
