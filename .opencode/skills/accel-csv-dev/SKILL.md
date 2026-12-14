---
name: accel-csv development
description: Use when changing code, tests, or docs in the accel-csv repository (PDF stock-transfer to SKU x Serial CSV/xlsx converter). Covers module map, invariants, gate commands, and the git flow this repo uses.
---

# accel-csv — repo guide

แปลง PDF ใบโอนสินค้า (IT City, ไฟล์ `TRB*.pdf`) เป็นตาราง **SKU x Serial** (CSV/xlsx)
หรือ long list (`SKU,SN`) ต่อ 1 แถว

## Module map

| ไฟล์ | หน้าที่ |
| --- | --- |
| `src/accel_csv/parser.py` | pdfplumber อ่าน word แล้ว parse ตามพิกัด x — ดู skill `pdf-transfer-parser` ก่อนแก้ |
| `src/accel_csv/model.py` | รวมผลหลายไฟล์, dedup, สร้าง matrix, เขียน csv/xlsx |
| `src/accel_csv/cli.py` | CLI: `--input <ไฟล์/โฟลเดอร์>` `--output` `--xlsx` `--long` |
| `src/accel_csv/gui.py` | tkinter GUI (จำไฟล์ล่าสุดใน `gui_config.json`, default output = Downloads) |
| `src/accel_csv/__main__.py` | entry point `python -m accel_csv` |
| `tests/` | conftest มี helper `word(x0, text, top)` สำหรับสร้าง word dict ปลอม |

## Invariants ที่ห้ามพัง

- CSV ทุกตัวเขียนด้วย `encoding="utf-8-sig"` (Excel ไทยต้องมี BOM) และ `newline=""`
- dedup key คือ `(product_code, serial)` — ทำที่ `merge()` ไม่ใช่ที่ parser
- ลำดับ SKU และลำดับ serial ต้องคงลำดับที่พบ (ใช้ `OrderedDict` + `_dedup_keep_order`)
- matrix: header = SKU, เติม `""` เมื่อ serial ของคอลัมน์นั้นหมด
- `write_xlsx` import `openpyxl` แบบ lazy — ต้องไม่ทำให้ผู้ใช้ที่ไม่ได้ใช้ xlsx ต้องติดตั้ง lib นี้
- parse error ของไฟล์ใดไฟล์หนึ่งต้องไม่ทำให้ทั้ง batch ล้ม (`parse_many` เก็บใน report)

## Gate (ต้องผ่านก่อนเปิด PR)

```sh
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

หรือ `scripts\run_tests.bat` (สร้าง report ที่ `reports/`)

- ใน environment ที่ Temp ปกติเขียนไม่ได้ ให้เติม
  `--basetemp=C:\Users\pratc\AppData\Local\Temp\opencode\pt1` หรือให้สคริปต์จัดการ:
  `scripts\run_tests.bat "C:\Users\pratc\AppData\Local\Temp\opencode\pt1"`
  (หรือ `set "PYTEST_BASETEMP=<โฟลเดอร์>"`; argument ชนะ env var)
- ถ้าไม่มี `tests/fixtures/TRB*.pdf` เทสต์ที่ใช้ PDF จริงจะ skip (~31 ตัว)
  ต้องบอกใน PR ว่าได้/ไม่ได้รันชุดนั้น

## Git flow (รายละเอียดเต็มใน CONTRIBUTING.md)

- `main` = release, `development` = integration, งานแตกจาก `development` เป็น `<type>/<slug>`
- 1 issue = 1 branch = 1 PR; commit แบบ Conventional Commits (อังกฤษ, หัวข้อสั้น)
- เจ้าของ repo เป็นคน merge — agent ทำถึงขั้นเปิด PR เท่านั้น
- PR → `development` ใช้ merge commit; `development` → `main` ใช้ squash
- **merge เข้า `development` ไม่ปิด issue ให้** — `Closes #N` ทำงานเฉพาะ base เป็น `main`
  หลัง merge ต้องปิดเอง: `gh issue close <n> --reason completed` พร้อม comment อ้าง PR + merge commit
  (ถ้าทำงานถึงขั้นเปิด PR ให้แจ้ง owner ว่าเป็นขั้นตอนที่เหลือ)

## ข้อควรระวัง

- อย่า commit `tests/fixtures/*.pdf`, CSV ผลลัพธ์, `gui_config.json`, `reports/`
- `requirements.txt` มี openpyxl เป็น runtime dep เพราะ `--xlsx` ใช้
- README และ `tests/fixtures/README.md` เป็นเอกสารผู้ใช้ — แก้พฤติกรรมต้องอัปเดตด้วย
