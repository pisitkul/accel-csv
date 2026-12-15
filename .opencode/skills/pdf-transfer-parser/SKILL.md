---
name: pdf-transfer-parser
description: Use when modifying or debugging src/accel_csv/parser.py in accel-csv — the coordinate-based pdfplumber parser for IT City stock-transfer PDFs (Product Code / Serial layout, cross-page serials, synthetic word tests).
---

# PDF transfer parser (src/accel_csv/parser.py)

ตารางใน PDF วาดด้วย rect/curve ทำให้ `page.extract_tables()` ใช้ไม่ได้
จึง parse จาก **พิกัด x ของ word** (`page.extract_words(use_text_flow=False, keep_blank_chars=False)`)

## กติกาพิกัด (ค่าคงที่ในไฟล์)

| ค่า | ความหมาย |
| --- | --- |
| `CODE_X0_MIN, CODE_X0_MAX = 40.0, 68.0` | คอลัมน์ Product Code |
| `CODE_RE = ^[A-Z]{2,4}\d?-\d{3,7}$` | รูปแบบรหัสสินค้า เช่น `CO6-010744`, `MNL-002265` |
| `SERIAL_MARKER_X0_MIN, SERIAL_MARKER_X0_MAX = 55.0, 75.0` | ตำแหน่งคำว่า `Serial` |
| `SERIAL_X0_MIN = 85.0` | serial token ต้องเริ่มที่ x0 ≥ 85 |
| `MIN_SERIAL_LEN = 4` | กัน token ขยะสั้น ๆ |
| `TOK_RE = ^[A-Za-z0-9][A-Za-z0-9-]*$` | ตัวอักษร/ตัวเลข/ขีด เท่านั้น |

## อัลกอริทึม (`parse_page_words`)

1. จัดกลุ่ม word เป็นบรรทัดด้วย `round(top, 1)` แล้วเรียงบรรทัดจากบนลงล่าง, ภายในบรรทัดเรียงตาม `x0`
2. ถ้าบรรทัดมี Product Code ที่ x อยู่ในช่วง 40–68 → ตั้ง `current_product` และ `collecting = False` แล้วข้ามบรรทัดนั้น
3. ถ้าบรรทัดมีคำว่า `Serial` ที่ x 55–75 → `collecting = True`
4. เก็บ token ที่ `x0 >= 85`, ผ่าน `TOK_RE`, ยาว ≥ 4 และต่อท้าย `result[current_product]`
5. ถ้า `collecting` แล้วเจอบรรทัดที่ไม่มี token และไม่ใช่ marker → ปิด collector
6. dedup แบบคงลำดับ (`_dedup_keep_order`) ก่อนคืนค่า

`parse_pdf` วนทุกหน้าแล้วต่อ list ของ product เดียวกันเข้าด้วยกัน

## Bug ที่รู้อยู่แล้ว (issue #1)

Product code อยู่ล่างสุดของหน้า แล้ว serial ไปต่อหน้าถัดไป → serial หาย/คอลัมน์ว่าง
สาเหตุเชิงโครงสร้าง: `parse_page_words` เป็น stateless ต่อหน้า (`current_product`/`collecting`
รีเซ็ตทุกหน้า) และ `parse_pdf` แค่ต่อ dict ของแต่ละหน้า
ถ้าจะแก้: ต้องส่ง state ข้ามหน้า (product ที่ยังเปิดอยู่ + collecting) หรือรวม word ของทุกหน้า
ก่อน parse — **ห้ามแก้threshold ให้กว้างขึ้นเรื่อย ๆ** เพราะจะกลืนข้อความอื่นเข้ามาเป็น serial

## เทสต์

- unit: `tests/test_parser.py` สร้าง word ปลอมด้วย `word(x0, text, top=100.0)` จาก `tests/conftest.py`
  (ฟังก์ชันนี้คืน dict `{"x0", "top", "text"}`) — เขียนเคส layout ใหม่ได้โดยไม่ต้องมีไฟล์ PDF
- integration: `tests/test_integration.py` ใช้ PDF จริง — จำนวนไฟล์ที่ต้องมีและตัวเลข baseline
  (golden, merged, รายไฟล์) ดูที่ [`tests/fixtures/README.md`](../../../tests/fixtures/README.md) ที่เดียว
  - ไม่มี `tests/fixtures/TRB*.pdf` เลย → `FIXTURES_PRESENT` (`tests/conftest.py`) เป็น `False`
    → `pytestmark` skip ทั้ง module
  - มีไฟล์แต่ไม่ครบชุดตาม README หรือไม่ตรง baseline → เทสต์รันแล้ว fail (ไม่ skip)
- ก่อนแก้ parser ควรมีเคสที่ fail ก่อน (ทดสอบ red → green) และรัน `ruff check` + `pytest -q`

## กระบวนการ debug

ใช้ skill `systematic-debugging`: reproduce ด้วย PDF/word fixture → minimise → ตั้งสมมติฐาน
เรื่องพิกัดหรือ state ข้ามหน้า → ทดสอบด้วย word ปลอม → แก้ root cause → เพิ่ม regression test
ระวัง: ตัวเลขพิกัดขึ้นกับ font/ขนาดหน้ากระดาษของ PDF ต้นฉบับ — อย่าปรับให้พอดีไฟล์เดียว
