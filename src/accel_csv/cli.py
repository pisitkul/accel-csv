"""CLI for converting TRB*.pdf (ใบโอนสินค้า) into a SKU x Serial CSV.

Examples:
  python -m accel_csv --input "C:/Users/admin/Downloads"
  python -m accel_csv --input file1.pdf file2.pdf --output out.csv --xlsx --long
"""

import argparse
import sys

from .model import (
    build_matrix,
    collect_pdfs,
    default_output_path,
    get_downloads_dir,
    merge,
    parse_many,
    write_csv,
    write_long_csv,
    write_xlsx,
)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Convert stock-transfer PDFs (TRB*.pdf) into a SKU x Serial CSV.")
    ap.add_argument(
        "--input",
        nargs="+",
        required=True,
        help="PDF files or folders containing TRB*.pdf",
    )
    ap.add_argument("--output", default=None, help="Output CSV path (default auto name)")
    ap.add_argument("--xlsx", action="store_true", help="Also write .xlsx output")
    ap.add_argument("--long", action="store_true", help="Also write a long (SKU, SN) list CSV")
    args = ap.parse_args(argv)

    paths = collect_pdfs(args.input)
    if not paths:
        print("No TRB*.pdf files found.", file=sys.stderr)
        return 1

    fileset, report = parse_many(paths)
    merged = merge(fileset)
    headers, rows = build_matrix(merged)

    base = get_downloads_dir()
    out_path = args.output or default_output_path(base)

    write_csv(headers, rows, out_path)
    print("OK: {} files parsed, {} failed".format(report["files_ok"], report["files_failed"]))
    print("    {} products, {} serials".format(len(headers), sum(map(len, merged.values()))))
    print("    -> {}".format(out_path))

    if args.long:
        long_path = out_path.rsplit(".", 1)[0] + "_long.csv"
        write_long_csv(merged, long_path)
        print("    -> {}".format(long_path))

    if args.xlsx:
        xlsx_path = out_path.rsplit(".", 1)[0] + ".xlsx"
        write_xlsx(merged, xlsx_path, with_long_sheet=args.long)
        print("    -> {}".format(xlsx_path))

    for name, msg in report["errors"]:
        print("  ERR {}: {}".format(name, msg))
    return 0


if __name__ == "__main__":
    sys.exit(main())
