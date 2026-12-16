import glob
import json
import os

import pytest

from trb_converter.model import parse_many

EXTRA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures_extra")
BASELINE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures_extra_baseline.json")
EXTRA_PDFS = sorted(glob.glob(os.path.join(EXTRA_DIR, "TRB*.pdf")))

pytestmark = [
    pytest.mark.skipif(
        not EXTRA_PDFS,
        reason="extended PDF fixtures (tests/fixtures_extra/*.pdf) are kept local only",
    ),
    pytest.mark.skipif(
        not os.environ.get("RUN_EXTENDED_FIXTURES"),
        reason="set RUN_EXTENDED_FIXTURES=1 to run the optional extended corpus",
    ),
]


def test_extended_fixtures_match_baseline():
    with open(BASELINE_PATH, encoding="utf-8") as handle:
        baseline = json.load(handle)

    names = [os.path.basename(path) for path in EXTRA_PDFS]
    assert names == sorted(baseline), (
        "extended fixture set differs from tests/fixtures_extra_baseline.json; "
        "update the baseline deliberately when adding/removing extra PDFs"
    )

    fileset, report = parse_many(EXTRA_PDFS)
    assert report["files_failed"] == 0
    assert report["files_ok"] == len(EXTRA_PDFS)

    problems = []
    for path in EXTRA_PDFS:
        name = os.path.basename(path)
        result = fileset[path]
        actual = (len(result), sum(len(v) for v in result.values()))
        expected = (baseline[name]["products"], baseline[name]["serials"])
        if actual != expected:
            problems.append(f"{name}: expected {expected}, got {actual}")

    assert not problems, "extended fixture baseline drifted:\n" + "\n".join(problems)
