---
name: pdf-transfer-parser
description: Use when modifying or debugging src/trb_converter/parser.py in accel-csv — the coordinate-based pdfplumber parser for IT City stock-transfer PDFs (Product Code / Serial layout, cross-page serials, synthetic word tests).
---

# PDF transfer parser (src/trb_converter/parser.py)

ตารางใน PDF วาดด้วย rect/curve ทำให้ `page.extract_tables()` ใช้ไม่ได้
จึง parse จาก **พิกัด x ของ word** (`page.extract_words(use_text_flow=False, keep_blank_chars=False)`)

## กติกาพิกัด (ค่าคงที่ในไฟล์)

| ค่า | ความหมาย |
| --- | --- |
| `CODE_X0_MIN, CODE_X0_MAX = 40.0, 68.0` | คอลัมน์ Product Code |
| `CODE_RE = ^[A-Z]{2,4}\d?-\d{3,7}$` | รูปแบบรหัสสินค้า เช่น `CO6-010744`, `MNL-002265` |
| `SERIAL_MARKER_X0_MIN, SERIAL_MARKER_X0_MAX = 55.0, 75.0` | ตำแหน่งคำว่า `Serial` |
| `SERIAL_X0_MIN = 85.0` | serial token ต้องเริ่มที่ x0 ≥ 85 |
| `SHIP_X0_MIN, SHIP_X0_MAX = 405.0, 445.0` | คอลัมน์ Ship (จำนวนสินค้า) ขวาสุดของตาราง |
| `SHIP_RE = ^\d+$` | รูปแบบตัวเลข Ship ที่ใช้จับคู่ |
| `SHIP_ROW_TOLERANCE = 6.0` | ระยะ `top` ที่ยอมให้จับ Ship ในแถวเดียวกับ Product |
| `SERIAL_LINE_TOLERANCE = 20.0` | ระยะที่ถือว่า serial ยังอยู่ใน serial block เดิม (ต่อเนื่องข้ามบรรทัด) |
| `DIAG_MAX_SAMPLES = 5` | จำนวน sample ที่โหมดวินิจฉัยรายงานต่อหมวด |
| `MIN_SERIAL_LEN = 4` | กัน token ขยะสั้น ๆ |
| `TOK_RE = ^[A-Za-z0-9][A-Za-z0-9-]*$` | ตัวอักษร/ตัวเลข/ขีด เท่านั้น |
| `HEADER_PRODUCT_X0_MIN/MAX = 50, 70`, `HEADER_CODE_X0_MIN/MAX = 85, 115` | ตรวจแถว table header ที่ซ้ำทุกหน้า (`Product` x≈58 + `Code` x≈100) |
| `HEADER_LINE_TOLERANCE = 3.0` | กันบรรทัด `Barcode` ที่ top ต่างจาก header เล็กน้อย |

## อัลกอริทึม (`parse_page_words`)

1. จัดกลุ่ม word เป็นบรรทัดด้วย `round(top, 1)` แล้วเรียงบรรทัดจากบนลงล่าง, ภายในบรรทัดเรียงตาม `x0`
2. ถ้าบรรทัดนั้นเป็น table header (`Product` ที่ x 50–70 และ `Code` ที่ x 85–115)
   → ข้ามบรรทัดนั้นและบรรทัดในระยะ `HEADER_LINE_TOLERANCE` โดยไม่เปลี่ยน state
3. ถ้าบรรทัดมี Product Code ที่ x อยู่ในช่วง 40–68 → ตั้ง `current_product` และ `collecting = False` แล้วข้ามบรรทัดนั้น
4. ถ้าบรรทัดมีคำว่า `Serial` ที่ x 55–75 → `collecting = True`
5. เก็บ token ที่ `x0 >= 85`, ผ่าน `TOK_RE`, ยาว ≥ 4 และต่อท้าย `result[current_product]`
6. ถ้า `collecting` แล้วเจอบรรทัดที่ไม่มี token และไม่ใช่ marker → ปิด collector
7. dedup แบบคงลำดับ (`_dedup_keep_order`) ก่อนคืนค่า

`parse_page_words(words, state=None)` รับ `state` dict (คีย์ `current_product`,
`collecting`) แบบ mutable เพื่อ carry ข้ามหน้า — ถ้าไม่ส่งมาจะเริ่ม state ใหม่ทุกครั้ง
`parse_pdf` สร้าง `state = {}` ครั้งเดียวแล้วส่งต่อทุกหน้า และรวม list ของ product เดียวกัน

## Cross-page serials (issue #1)

Product code อยู่ล่างสุดของหน้า แล้ว serial ไปต่อหน้าถัดไป (หรือหน้าใหม่เริ่มด้วย
`Serial:` / token ต่อเนื่องโดยไม่มีแถว SKU ซ้ำ) — แก้โดย carry state ข้ามหน้าแล้ว
กรอง table header ที่ซ้ำทุกหน้า (รวม `Barcode` ที่ top ต่างเล็กน้อย) ไม่ให้เป็น serial ปลอม
ห้ามขยาย threshold ให้กว้างขึ้นเรื่อย ๆ เพราะจะกลืนข้อความอื่นเข้ามาเป็น serial

fixture จริงในชุด core 31 ไฟล์มี layout นี้หลายไฟล์ เช่น `TRB018326071700025-Tranfer.pdf`
(50→53 serials), `TRB018326080800010-Tranfer (3).pdf` (154→174) และอีก 7 ไฟล์ที่คัดเข้า core
จาก extended corpus (`TRB...080900004`, `081500011`, `082500030`, `082700161`, `091100199`,
`102400035 (1)`, `111200031`); รวม core 31 ไฟล์ 190→207 products / 1510→2378 serials

## Ship-count validation + โหมดวินิจฉัย

- `_extract_ship_counts(lines)` อ่านจำนวน Ship (x 405–445, `SHIP_RE`) ที่แถวเดียวกับ Product
  (`SHIP_ROW_TOLERANCE`) แล้วสะสมลง `state["ship_counts"]` (OrderedDict product→Ship) ต่อเนื่องข้ามหน้า;
  `src/trb_converter/model.py` เอาไปเทียบกับจำนวน serial หลัง dedup → warning `ขาด`/`เกิน` (ถ้าอ่าน Ship ไม่ได้ให้ข้ามการตรวจ)
- `diagnose_page_words(words, state=None)` — read-only: นับ layout candidates (code / marker / token)
  ต่อหน้า ไม่ parse เป็น product/serial; ใช้ `state` ร่วมเพื่อให้ serial ที่ต่อข้ามหน้ายังถูกรวม
- `diagnose_pdf(path)` + `format_diagnostic(diagnostic)` — ใช้ใน dry-run ของ GUI (โหมดวินิจฉัย)
  เพื่อ preview products/serials + เตือน layout ก่อน export

## เทสต์

- unit: `tests/test_parser.py` สร้าง word ปลอมด้วย `word(x0, text, top=100.0)` จาก `tests/conftest.py`
  (ฟังก์ชันนี้คืน dict `{"x0", "top", "text"}`) — เขียนเคส layout ใหม่ได้โดยไม่ต้องมีไฟล์ PDF
- integration: `tests/test_integration.py` ใช้ PDF จริง — จำนวนไฟล์ที่ต้องมีและตัวเลข baseline
  (golden, merged, รายไฟล์) ดูที่ [`tests/fixtures/README.md`](../../../tests/fixtures/README.md) ที่เดียว
  - ไม่มี `tests/fixtures/TRB*.pdf` เลย → `FIXTURES_PRESENT` (`tests/conftest.py`) เป็น `False`
    → `pytestmark` skip ทั้ง module
  - มีไฟล์แต่ไม่ครบชุดตาม README หรือไม่ตรง baseline → เทสต์รันแล้ว fail (ไม่ skip)
- extended corpus (optional): `tests/fixtures_extra/` เก็บ PDF ที่ไม่อยู่ใน core 31 ไฟล์
  (ไม่ commit, gitignore) — `tests/test_fixtures_extra.py` skip ถ้าไม่มีไฟล์หรือไม่ได้ตั้ง
  `RUN_EXTENDED_FIXTURES=1`; เมื่อสั่งรันจะเทียบ products/serials กับ
  `tests/fixtures_extra_baseline.json`; กติกาการคัดไฟล์เข้า core
  และการอัปเดต baseline ดู [`tests/fixtures/README.md`](../../../tests/fixtures/README.md)
- ก่อนแก้ parser ควรมีเคสที่ fail ก่อน (ทดสอบ red → green) และรัน `ruff check` + `pytest -q`

## กระบวนการ debug

ใช้ skill `systematic-debugging`: reproduce ด้วย PDF/word fixture → minimise → ตั้งสมมติฐาน
เรื่องพิกัดหรือ state ข้ามหน้า → ทดสอบด้วย word ปลอม → แก้ root cause → เพิ่ม regression test
ระวัง: ตัวเลขพิกัดขึ้นกับ font/ขนาดหน้ากระดาษของ PDF ต้นฉบับ — อย่าปรับให้พอดีไฟล์เดียว
