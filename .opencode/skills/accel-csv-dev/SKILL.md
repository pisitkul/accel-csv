---
name: accel-csv development
description: Use when changing code, tests, or docs in the accel-csv repository (PDF stock-transfer to SKU x Serial CSV/xlsx converter). Covers module map, invariants, gate commands, and the git flow this repo uses.
---

# accel-csv — repo guide

แปลง PDF ใบโอนสินค้า (IT City, ไฟล์ `TRB*.pdf`) เป็นตาราง **SKU x Serial** (CSV/xlsx)

## Module map

| ไฟล์ | หน้าที่ |
| --- | --- |
| `src/trb_converter/parser.py` | pdfplumber อ่าน word แล้ว parse ตามพิกัด x — ดู skill `pdf-transfer-parser` ก่อนแก้ |
| `src/trb_converter/model.py` | รวมผลหลายไฟล์, dedup, สร้าง matrix, เขียน csv/xlsx |
| `src/trb_converter/gui.py` | tkinter GUI (จำไฟล์ล่าสุดใน `gui_config.json`, โฟลเดอร์ปลายทางต้องให้ผู้ใช้เลือกเอง; `Downloads` เป็นเพียง initialdir สำรองของ dialog และโฟลเดอร์ล่าสุดใน config มาก่อน) |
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
- ถ้าไม่มี `tests/fixtures/TRB*.pdf` เทสต์ที่ใช้ PDF จริงจะ skip (~29 ตัว)
  ต้องบอกใน PR ว่าได้/ไม่ได้รันชุดนั้น

## Git flow (รายละเอียดเต็มใน CONTRIBUTING.md)

- `main` = release, `development` = integration, งานแตกจาก `development` เป็น `<type>/<slug>`
- 1 issue = 1 branch = 1 PR; commit แบบ Conventional Commits (อังกฤษ, หัวข้อสั้น)
- เจ้าของ repo เป็นคน merge — agent ทำถึงขั้นเปิด PR เท่านั้น
- PR → `development` ใช้ merge commit; `development` → `main` ใช้ squash
- release ต้องแตะ `__version__` (`src/trb_converter/__init__.py`) + `CHANGELOG.md` (กำหนดวันที่ของเวอร์ชัน
  และเพิ่มหัวข้อ `## Full Changelog` ถ้ามีการอ้างถึง) — ดู `CONTRIBUTING.md` หัวข้อ Release
- **merge เข้า `development` ไม่ปิด issue ให้** — `Closes #N` ทำงานเฉพาะ base เป็น `main`
  หลัง merge ต้องปิดเอง: `gh issue close <n> --reason completed` พร้อม comment อ้าง PR + merge commit
  (ถ้าทำงานถึงขั้นเปิด PR ให้แจ้ง owner ว่าเป็นขั้นตอนที่เหลือ)

## Docs & skill ที่ต้องอัปเดตเมื่อแก้

อัปเดตเอกสาร/skill ใน PR เดียวกับโค้ด (ไม่รอ reviewer เป็นด่านหลัง) — ถ้าต้องเขียน/แก้ skill
ให้โหลด global skill `skill-creator` ก่อน:

| ถ้าเปลี่ยน... | ต้องอัปเดต |
| --- | --- |
| พฤติกรรม/วิธีใช้ GUI | `README.md` (จำนวนเทสต์/คำสั่งติดตั้งด้วย) |
| parser layout / extracted data / fixture baseline | `tests/fixtures/README.md` + skill `pdf-transfer-parser` (ถ้าแตะ `src/trb_converter/parser.py`) |
| gate / branch / commit / PR flow | `CONTRIBUTING.md` |
| release / version / user-facing change | `__version__` (`src/trb_converter/__init__.py`) + `CHANGELOG.md` ตาม `CONTRIBUTING.md` หัวข้อ Release (ตอน release ไม่ใช่ทุก PR) |
| workflow ของ agent / เกณฑ์ review | `.opencode/commands/*`, `.opencode/skills/*`, `.opencode/agents/*` (skill → ใช้ global `skill-creator`) |

## ข้อควรระวัง

- อย่า commit `tests/fixtures/*.pdf`, CSV ผลลัพธ์, `gui_config.json`, `reports/`
- `requirements.txt` มี openpyxl เป็น runtime dep เพราะการสร้างไฟล์ .xlsx ใช้
- README และ `tests/fixtures/README.md` เป็นเอกสารผู้ใช้ — แก้พฤติกรรมต้องอัปเดตด้วย
