# accel-csv

![tests](https://github.com/pisitkul/accel-csv/actions/workflows/tests.yml/badge.svg)

แปลง PDF ใบโอนสินค้า (`TRB*.pdf`) หลายไฟล์ ให้เป็น CSV ไฟล์เดียวในรูปแบบเมทริกซ์
(คอลัมน์ = Product Code / SKU, แถว = Serial ตามคอลัมน์ของสินค้านั้น) — ไม่มีคอลัมน์ order

## ความต้องการ
- Python 3.9+ (ทดสอบกับ 3.12)
- `pip install -r requirements.txt` (pdfplumber)

## วิธีใช้

### GUI (แนะนำ)
ดับเบิ้ลคลิก `run_gui.bat` แล้วเลือกไฟล์/โฟลเดอร์ PDF -> กด "สร้าง CSV"

หรือรันตรง: `python gui.py`

หมายเหตุ: เปิดใหม่รายการไฟล์เริ่มว่าง (ไม่ค้างไฟล์เก่า) ไฟล์ผลลัพธ์เริ่มต้นจะอยู่ที่
โฟลเดอร์ `Downloads` เปลี่ยนที่เก็บเองได้ด้วยช่อง "ไฟล์ผลลัพธ์" หรือปุ่ม `...`
และพาธจะถูกจำไว้ครั้งถัดไป

ปุ่ม "เปิดโฟลเดอร์ผลลัพธ์" จะเปิดโฟลเดอร์ของไฟล์นั้นจริง ถ้าโฟลเดอร์หายหรือเปิดไม่ได้
จะมีข้อความแจ้งแทนการเงียบ

### Command Line
```
python app.py --input "C:/Users/admin/Downloads" --output out.csv
python app.py --input file1.pdf file2.pdf --xlsx --long
```
- `--input` รับไฟล์ PDF หรือโฟลเดอร์ (scan หา `TRB*.pdf`)
- `--output` ไม่ใส่จะได้ชื่ออัตโนมัติ `accel_YYYYMMDD_HHMM.csv` ในโฟลเดอร์ `Downloads`
- `--xlsx` สร้างไฟล์ Excel เพิ่ม (openpyxl)
- `--long` สร้างลิสต์ยาว 2 คอลัมน์ `SKU,SN` เพิ่ม

## เทส
ชุดข้อมูลอ้างอิง (PDF จริง 24 ไฟล์) อยู่ใน `tests/fixtures/` แล้ว — เทสต์ไม่ต้องพึ่งโฟลเดอร์
Downloads ของเครื่อง

**หมายเหตุความเป็นส่วนตัว:** ไฟล์ PDF ใบโอนเป็นเอกสารของบริษัท จึงถูก gitignore
(ไม่ถูก commit ขึ้น repo) เทสต์ที่ต้องใช้ PDF จริง (golden 22/43, baseline, 190/1487,
CLI/GUI e2e) จะ **skip อัตโนมัติ** เมื่อไม่มีไฟล์ PDF อยู่ใน `tests/fixtures/`
(บน GitHub CI เห็นเป็น skipped ไม่ใช่ fail) ส่วนเทสต์อื่น (~58 เทสต์) ที่ไม่ได้อ่าน PDF
จริงจะรันเสมอทุกเครื่อง

```
python -m pytest -q
```
- golden `TRB018326080800044-Tranfer.pdf` => 22 products / 43 serials
- ทุกไฟล์ baseline รายไฟล์ (products, serials) parametrized ใน `test_integration.py`
- merge ทั้งชุด => 190 products / 1487 serials
- เทสต์ CLI end-to-end, unit (layout คำสังเคราะห์), fuzz, writer/gui/model
- GUI (`tests/test_gui.py`) ทดสอบแบบ widget จริง headless (window ถูกซ่อน):
  เปิด App จริง, เลือก/ลบไฟล์, ยืนยันการทับไฟล์, รัน generate() จนจบผ่าน mainloop() จริง
  (worker thread จริง), และเรียก main() ยืนยันเปิดได้ไม่ crash —
  ถ้าเครื่องไม่มี display/Tcl จะ skip ทั้งไฟล์อัตโนมัติ

## คุณภาพโค้ด + รายงานเทสต์
รันทั้งหมดทีเดียว (lint -> compileall -> pytest พร้อม gen report):
```
scripts\run_tests.bat
```
ผลลัพธ์:
- `reports/junit.xml` (JUnit XML)
- `reports/test_report.html` (HTML รายงาน)
- `reports/coverage_html/` (ผล coverage ของ `parser.py` + `model.py`)

CLI (`app.py`) ถูกทดสอบแบบ end-to-end ผ่าน subprocess ใน `tests/test_cli.py`
(จึงไม่อยู่ใน coverage ที่วัดใน-process)

เทียบเท่ากับคำสั่ง manual:
```
python -m ruff check .
python -m ruff format --check .
python -m compileall -q parser.py model.py app.py gui.py tests
python -m pytest --junitxml=reports\junit.xml --cov=parser --cov=model --cov-report=term-missing --cov-report=html:reports\coverage_html --html=reports\test_report.html
```

ถ้าเครื่องเขียน temp ปกติไม่ได้ (เช่น sandbox ที่ `Temp\pytest-of-<user>` ถูกปฏิเสธสิทธิ์)
ให้ส่งโฟลเดอร์ที่เขียนได้เป็น argument — สคริปต์จะเติม `--basetemp` ให้ pytest:
```
scripts\run_tests.bat "C:\Temp\pytest base"
```
หรือตั้ง `set "PYTEST_BASETEMP=C:\Temp\pytest base"` แล้วรัน `scripts\run_tests.bat`
ถ้าใส่ทั้งคู่ argument ชนะ env var; ไม่ใส่ทั้งสองอย่าง = ใช้ temp default ของ OS (พฤติกรรมเดิม)

path มีช่องว่างให้ใส่ quote เสมอ สคริปต์ตัด backslash ท้ายให้เองและแปลงเป็น absolute path
โฟลเดอร์ basetemp ควรเป็นที่ว่างสำหรับงานชั่วคราว — pytest จะล้างและสร้างใหม่ทุกครั้งที่รัน

ต้องการ install dev dependencies: `pip install -r requirements-dev.txt` (ruff, pytest-cov, pytest-html)

## หมายเหตุ
- อ่านได้เฉพาะ PDF รูปแบบใบโอนสินค้า (ตารางที่วาดด้วย rects/curves,
  วาดด้วยตำแหน่ง x: Product Code ที่ x~54, serial เริ่มที่ x>=85 หลังคำว่า Serial)
- ไฟล์หลายไฟล์ที่มี Request_No. เดียวกัน (เช่น -Tranfer, (1), (2)) จะ dedup กัน
  ให้ key = (SKU, serial) — serial เดียวกันไม่เข้ารวม 2 ครั้ง
- CSV เขียนด้วย UTF-8 with BOM เพื่อเปิดใน Excel เป็นภาษาไทยได้ปกติ
- serial ที่สั้นเกินไป/ผิดรูปแบบ จะถูกตัดออกเงียบ; ถ้าสินค้าตัวไหนไม่มี serial
  จะเหลือคอลัมน์ว่าง

## โครงสร้าง
- `parser.py` — อ่าน PDF, จับคู่ product + serial จากพิกัดคำ
- `model.py` — รวมไฟล์, dedup, สร้าง matrix, เขียน CSV / xlsx / long list
- `app.py` — CLI
- `gui.py` — Desktop GUI (tkinter)
- `tests/` — unit, property/fuzz, integration พร้อมชุดข้อมูลจริงใน `tests/fixtures/`
- `scripts/run_tests.bat` — lint + compileall + pytest พร้อม gen รายงาน
- `.github/workflows/tests.yml` — CI: รัน test gate อัตโนมัติเมื่อ push/PR

## License
MIT — ดูรายละเอียดใน [LICENSE](LICENSE)