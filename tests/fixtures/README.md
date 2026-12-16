# Fixtures

โฟลเดอร์นี้ใช้เก็บ PDF ใบโอนสินค้า (`TRB*.pdf`) สำหรับเทสต์ integration

**ไฟล์ PDF ไม่ได้อยู่ใน repo** — เป็นเอกสารของบริษัท จึงถูก `.gitignore`
(`tests/fixtures/*.pdf`) repo มีแค่ README ไฟล์นี้

## ต้องมีอะไร

- ไฟล์ `TRB*.pdf` จำนวน **24 ไฟล์** ชื่อตรงกับตารางด้านล่าง (ตัวเลขในชื่อไฟล์สำคัญ
  เพราะเทสต์อ้างชื่อเต็ม)
- ต้องมี Python + dependencies: `pip install -r requirements.txt -r requirements-dev.txt`
  (pdfplumber สำหรับอ่าน PDF, pytest สำหรับรันเทสต์)
- ไม่ต้อง commit ไฟล์เหล่านี้ (gitignore กันไว้ให้แล้ว)

## วิธีเตรียม fixture บนเครื่องใหม่

1. หาไฟล์ใบโอนจากเครื่องที่ใช้งานจริง — ปกติอยู่ในโฟลเดอร์ `Downloads`
   ของผู้ใช้ (ชื่อไฟล์ขึ้นต้นด้วย `TRB`) หรือขอชุดอ้างอิงจากคนที่ถืออยู่
2. คัดลอกทั้ง 24 ไฟล์ลง `tests/fixtures/` โดย **ไม่เปลี่ยนชื่อไฟล์**

   ```bat
   :: Windows (cmd)
   copy "%USERPROFILE%\Downloads\TRB*.pdf" tests\fixtures\
   ```

   ```sh
   # macOS / Linux
   cp ~/Downloads/TRB*.pdf tests/fixtures/
   ```

   ถ้าไฟล์อยู่ที่อื่น ให้ชี้ path ของโฟลเดอร์นั้นแทนที่ `Downloads`
3. ยืนยันจำนวนไฟล์ (ต้องได้ `24`)

   ```sh
   python -c "import glob; print(len(glob.glob('tests/fixtures/TRB*.pdf')))"
   ```

4. ยืนยันว่า parse ตรง baseline

   ```sh
   python -m pytest -q tests/test_integration.py
   ```

   ต้องผ่านทั้ง 28 เทสต์ (นับไฟล์ `test_all_fixtures_present` + golden + baseline รายไฟล์ 24
   + batch รวมชุด + dedup กลุ่ม multi-part)
   ถ้าเครื่องเขียน temp ปกติไม่ได้ ให้เติม `--basetemp=<โฟลเดอร์ที่เขียนได้>`

ถ้ายังไม่มีไฟล์เลย เทสต์ทั้งไฟล์นี้จะ skip (`PDF fixtures (TRB*.pdf) are kept local only`)
ถ้ามีไฟล์แต่ไม่ครบ 24 เทสต์จะรันแล้ว fail เช่น `test_all_fixtures_present` นับไม่ถึง 24,
`test_baseline_per_file` ของไฟล์ที่ขาด, `test_full_fixture_batch_counts` — และถ้าไฟล์ที่ขาดเป็น
golden หรือสมาชิกกลุ่ม `071600011` เทสต์ golden/dedup ก็ fail ด้วย

## Baseline ของชุดอ้างอิง

ค่าด้านล่างวัดจาก `parse_many` ต่อไฟล์ 1 ไฟล์ แล้ว `merge` — `products` คือจำนวน SKU
(เท่ากับจำนวนคอลัมน์ของ matrix) `serials` คือจำนวน serial ทั้งหมดของไฟล์นั้น
นับ **ก่อน** dedup ข้ามไฟล์

| # | ไฟล์ | products | serials |
| --- | --- | --- | --- |
| 1 | `TRB018326070900302-Tranfer.pdf` | 31 | 135 |
| 2 | `TRB018326071000009-Tranfer.pdf` | 15 | 38 |
| 3 | `TRB018326071100016-Tranfer.pdf` | 35 | 81 |
| 4 | `TRB018326071300048-Tranfer.pdf` | 18 | 60 |
| 5 | `TRB018326071300049-Tranfer.pdf` | 5 | 13 |
| 6 | `TRB018326071400018-Tranfer.pdf` | 27 | 144 |
| 7 | `TRB018326071600011-1.pdf` | 10 | 38 |
| 8 | `TRB018326071600011-2.pdf` | 13 | 34 |
| 9 | `TRB018326071600011-Tranfer.pdf` | 13 | 34 |
| 10 | `TRB018326071700025-Tranfer (1).pdf` | 7 | 28 |
| 11 | `TRB018326071700025-Tranfer (2).pdf` | 1 | 7 |
| 12 | `TRB018326071700025-Tranfer.pdf` | 16 | 53 |
| 13 | `TRB018326071800007-Tranfer.pdf` | 27 | 63 |
| 14 | `TRB018326072500011-Tranfer (1).pdf` | 39 | 120 |
| 15 | `TRB018326072500011-Tranfer(1).pdf` | 17 | 69 |
| 16 | `TRB018326072500011-Tranfer.pdf` | 39 | 120 |
| 17 | `TRB018326072600001-Tranfer.pdf` | 51 | 154 |
| 18 | `TRB018326080700046-Tranfer.pdf` | 20 | 36 |
| 19 | `TRB018326080800010-Tranfer (1).pdf` | 8 | 42 |
| 20 | `TRB018326080800010-Tranfer (2).pdf` | 6 | 76 |
| 21 | `TRB018326080800010-Tranfer (3).pdf` | 27 | 174 |
| 22 | `TRB018326080800010-Tranfer (4).pdf` | 4 | 7 |
| 23 | `TRB018326080800010-Tranfer.pdf` | 17 | 95 |
| 24 | `TRB018326080800044-Tranfer.pdf` | 22 | 43 |

ค่าที่เทสต์คาดหวัง (แก้พร้อมกันเมื่อ baseline เปลี่ยนจริง):

| การวัด | ค่า | เทสต์ |
| --- | --- | --- |
| จำนวนไฟล์ | 24 | `test_all_fixtures_present` |
| golden ไฟล์ #24 | 22 products / 43 serials | `test_golden_044_counts` |
| รวมทั้งชุดหลัง merge | 190 products / 1510 serials | `test_full_fixture_batch_counts` |
| กลุ่ม `071600011` (3 ไฟล์) | 106 serials ดิบ → 72 หลัง dedup | `test_multi_part_series_dedup` |

ค่าจริงอยู่ที่ค่าคงที่ `BASELINE` ใน `tests/test_integration.py` — ตารางนี้คัดลอกมา
เพื่อให้อ่านที่เดียวได้ ถ้าเปลี่ยนค่าที่นั่น ต้องอัปเดตตารางนี้ด้วย
(มีเทสต์ `tests/test_fixtures_readme.py` ตรวจว่าตารางนี้ตรงกับ `BASELINE` ทุกแถว)

## กติกา

- อย่าแก้ไฟล์ PDF ในโฟลเดอร์นี้ — ถ้าไฟล์เสีย ให้คัดลอกใหม่จากต้นฉบับ
- baseline เปลี่ยนได้เฉพาะเมื่อ **ต้นฉบับเปลี่ยน** หรือเมื่อแก้บั๊ก parser ที่ทำให้ข้อมูลเคยหาย
  (เช่น issue #1 cross-page serials) และต้องอธิบายเหตุผลใน PR ไม่ใช่แก้เพื่อให้เทสต์ผ่าน
  ถ้าตัวเลขไม่ตรงโดยไม่มีสาเหตุ ให้สงสัย `src/accel_csv/parser.py` ก่อนเสมอ
- ไฟล์ใหม่ที่ไม่ใช่ชุดอ้างอิง ห้ามใส่ในโฟลเดอร์นี้ (จะทำให้ `test_all_fixtures_present` fail)
