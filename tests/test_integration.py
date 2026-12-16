import glob
import os

import pytest
from conftest import FIXTURES_PRESENT

from trb_converter.model import build_matrix, merge, parse_many

pytestmark = pytest.mark.skipif(not FIXTURES_PRESENT, reason="PDF fixtures (TRB*.pdf) are kept local only")

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

# (filename, product_count, serial_count) measured from real parse on 2026-12-16
# after carrying product/serial collection state across pages. Core set = original
# 24 fixtures + 7 cross-page cases selected from the extended corpus.
BASELINE = [
    ("TRB018326070900302-Tranfer.pdf", 31, 135),
    ("TRB018326071000009-Tranfer.pdf", 15, 38),
    ("TRB018326071100016-Tranfer.pdf", 35, 81),
    ("TRB018326071300048-Tranfer.pdf", 18, 60),
    ("TRB018326071300049-Tranfer.pdf", 5, 13),
    ("TRB018326071400018-Tranfer.pdf", 27, 144),
    ("TRB018326071600011-1.pdf", 10, 38),
    ("TRB018326071600011-2.pdf", 13, 34),
    ("TRB018326071600011-Tranfer.pdf", 13, 34),
    ("TRB018326071700025-Tranfer (1).pdf", 7, 28),
    ("TRB018326071700025-Tranfer (2).pdf", 1, 7),
    ("TRB018326071700025-Tranfer.pdf", 16, 53),
    ("TRB018326071800007-Tranfer.pdf", 27, 63),
    ("TRB018326072500011-Tranfer (1).pdf", 39, 120),
    ("TRB018326072500011-Tranfer(1).pdf", 17, 69),
    ("TRB018326072500011-Tranfer.pdf", 39, 120),
    ("TRB018326072600001-Tranfer.pdf", 51, 154),
    ("TRB018326080700046-Tranfer.pdf", 20, 36),
    ("TRB018326080800010-Tranfer (1).pdf", 8, 42),
    ("TRB018326080800010-Tranfer (2).pdf", 6, 76),
    ("TRB018326080800010-Tranfer (3).pdf", 27, 174),
    ("TRB018326080800010-Tranfer (4).pdf", 4, 7),
    ("TRB018326080800010-Tranfer.pdf", 17, 95),
    ("TRB018326080800044-Tranfer.pdf", 22, 43),
    ("TRB018326080900004-Tranfer.pdf", 63, 257),
    ("TRB018326081500011-Tranfer.pdf", 23, 87),
    ("TRB018326082500030-Tranfer.pdf", 15, 73),
    ("TRB018326082700161-Tranfer.pdf", 14, 70),
    ("TRB018326091100199-Tranfer.pdf", 19, 119),
    ("TRB018326102400035-Tranfer (1).pdf", 24, 126),
    ("TRB018326111200031-Tranfer.pdf", 18, 136),
]

GOLDEN_PDF = os.path.join(FIXTURES, "TRB018326080800044-Tranfer.pdf")


def test_all_fixtures_present():
    paths = sorted(glob.glob(os.path.join(FIXTURES, "TRB*.pdf")))
    assert len(paths) == 31


def test_golden_044_counts():
    fileset, report = parse_many([GOLDEN_PDF])
    assert report["files_ok"] == 1
    assert report["files_failed"] == 0
    merged = merge(fileset)
    headers, _ = build_matrix(merged)
    assert len(headers) == 22
    assert sum(len(v) for v in merged.values()) == 43


@pytest.mark.parametrize(
    ("filename", "expected_products", "expected_serials"),
    BASELINE,
    ids=[row[0] for row in BASELINE],
)
def test_baseline_per_file(filename, expected_products, expected_serials):
    fileset, report = parse_many([os.path.join(FIXTURES, filename)])
    assert report["files_ok"] == 1
    assert report["files_failed"] == 0
    merged = merge(fileset)
    assert len(merged) == expected_products
    assert sum(len(v) for v in merged.values()) == expected_serials


def test_full_fixture_batch_counts():
    paths = sorted(glob.glob(os.path.join(FIXTURES, "TRB*.pdf")))
    fileset, report = parse_many(paths)
    assert report["files_ok"] == 31
    assert report["files_failed"] == 0
    merged = merge(fileset)
    headers, _ = build_matrix(merged)
    assert len(headers) == 207
    assert sum(len(v) for v in merged.values()) == 2378


def test_multi_part_series_dedup():
    family = [
        "TRB018326071600011-1.pdf",
        "TRB018326071600011-2.pdf",
        "TRB018326071600011-Tranfer.pdf",
    ]
    paths = [os.path.join(FIXTURES, name) for name in family]
    fileset, report = parse_many(paths)
    assert report["files_failed"] == 0
    raw = sum(sum(len(serials) for serials in res.values()) for res in fileset.values())
    merged = merge(fileset)
    uniq = sum(len(serials) for serials in merged.values())
    assert raw == 106
    assert uniq < raw  # overlapping parts deduplicated
    assert uniq == 72
