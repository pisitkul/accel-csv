# TRB Converter

![tests](https://github.com/pisitkul/accel-csv/actions/workflows/tests.yml/badge.svg)

แปลง PDF ใบโอนสินค้า (`TRB*.pdf`) หลายไฟล์ ให้เป็น CSV หรือ XLSX ไฟล์เดียวในรูปแบบเมทริกซ์
(คอลัมน์ = Product Code / SKU, แถว = Serial ตามคอลัมน์ของสินค้านั้น) — ไม่มีคอลัมน์ order

## ความต้องการ
- Python 3.12+ (testing และ CI ใช้ 3.12) — ผู้ใช้ทั่วไปไม่ต้องมี Python ถ้าใช้ installer
- `pip install -e .` (ติดตั้งแพ็กเกจ `trb_converter` + pdfplumber + openpyxl ตาม `pyproject.toml`)
  - ต้องมี editable install (หรือ `PYTHONPATH=src`) ก่อนใช้ `python -m trb_converter.gui`
  - ต้องการ dev tools ด้วย: `pip install -e ".[dev]"`

## ติดตั้ง (Windows Installer)

1. ดาวน์โหลด `TRBConverter-Setup-latest.exe` จาก URL ถาวรของ Cloudflare R2:
   `<public-base-url>/TRBConverter-Setup-latest.exe` (ดูวิธีตั้งค่า `<public-base-url>` ในหัวข้อ
   [Cloudflare R2](#cloudflare-r2-url-ดาวน์โหลดถาวร)) — ถ้าต้องการเวอร์ชันเจาะจงหรือย้อนหลัง
   ใช้ `TRBConverter-Setup-<version>.exe` จาก [GitHub Releases](https://github.com/pisitkul/accel-csv/releases)
2. ดับเบิ้ลคลิกเพื่อติดตั้ง — เป็นแบบ **per-user** (ไม่ต้องสิทธิ์ admin) ลงที่
   `%LOCALAPPDATA%\Programs\TRB Converter\`
3. เปิดโปรแกรมจาก Start Menu ชื่อ **TRB Converter** (มีตัวเลือก shortcut หน้า Desktop)
4. ถอนการติดตั้งผ่าน **Settings → Apps** (Add/Remove Programs) หรือ `unins000.exe`
   ในโฟลเดอร์ที่ติดตั้ง — **config ของผู้ใช้จะไม่ถูกลบ** (`%APPDATA%\trb-converter\gui_config.json`)

หมายเหตุ:
- รองรับ Windows x64; ยังไม่ได้ code signing จึงอาจเห็น SmartScreen warning
  (เลือก "More info" → "Run anyway")
- config เดิมจาก `accel-csv` (`%APPDATA%\accel-csv\gui_config.json`) ยังถูกอ่านเป็น fallback
  และการบันทึกจะเขียนลงตำแหน่งใหม่
- ยังไม่มี auto-update — ดาวน์โหลด installer รุ่นใหม่จาก URL ถาวรด้านบนแล้วติดตั้งทับได้

## Build installer (สำหรับผู้พัฒนา)

ต้องมี:
- Python 3.12+
- `pip install -r requirements.txt -r requirements-build.txt` และ `pip install --no-deps -e .`
- [Inno Setup](https://jrsoftware.org/isdl.php) 6.3 หรือ 7 (ต้องมี `ISCC.exe`;
  ถ้าอยู่นอก path มาตรฐานให้ตั้ง env `ISCC_PATH`)

```bat
python scripts\build_installer.py
```

ผลลัพธ์:
- `dist\TRBConverter\TRBConverter.exe` — PyInstaller onedir payload (`--windowed`, icon + assets)
- `dist\installer\TRBConverter-Setup-<version>.exe` — per-user installer (ชื่อ version มาจาก
  `__version__` ใน `src/trb_converter/__init__.py`)

Workflow `.github/workflows/release.yml` จะ build บน `windows-latest` เมื่อ push tag `vX.Y.Z`
(ต้องตรงกับ `__version__`) แล้วแนบ installer เข้า GitHub Release; รันแบบ manual ผ่าน
`workflow_dispatch` จะได้ artifact `windows-installer` โดยไม่สร้าง release

GUI แสดง version จาก `__version__` ในชื่อหน้าต่าง: `PDF -> SKU x Serial CSV / XLSX v<version>`

### Cloudflare R2 (URL ดาวน์โหลดถาวร)

เมื่อ push tag `vX.Y.Z` (หลัง build + แนบ GitHub Release) workflow จะอัปโหลด installer ขึ้น
Cloudflare R2 สอง key (ไม่ทำตอน `workflow_dispatch`):

- `TRBConverter-Setup-latest.exe` — อัปเดตทับทุก release ทำให้ URL เดิมชี้เวอร์ชันล่าสุดเสมอ
  (`Cache-Control: no-cache` เพื่อไม่ให้ browser/CDN ค้างไฟล์เก่า)
- `TRBConverter-Setup-<version>.exe` — เก็บแยกตามเวอร์ชันสำหรับ archive/rollback
  (`Cache-Control: public, max-age=31536000, immutable`)

ตั้งค่าครั้งแรก (เจ้าของ repo ทำครั้งเดียว):

1. สร้าง R2 bucket ชื่อ `accel-csv` (เปลี่ยนได้ผ่าน GitHub repository variable
   `CLOUDFLARE_R2_BUCKET`)
2. เปิด public access ของ bucket — แนะนำ custom domain หรือใช้ Public Development URL (`r2.dev`)
   แล้วนำ base URL (ท้ายด้วย `/`) มาใช้เป็น `<public-base-url>`
3. สร้าง Cloudflare API token ที่มีสิทธิ์ Account → Workers R2 Storage → Edit และดู Account ID
4. เพิ่ม GitHub repository secrets `CLOUDFLARE_API_TOKEN` และ `CLOUDFLARE_ACCOUNT_ID`
   (ห้าม commit credential ลง repo)
5. URL ดาวน์โหลดถาวรคือ `<public-base-url>/TRBConverter-Setup-latest.exe`
   (ควรเอา URL จริงมาแทน `<public-base-url>` ในเอกสารนี้หลังตั้งค่าเสร็จ)

ถ้ายังไม่ได้ตั้ง secrets workflow จะข้ามขั้น upload นี้พร้อม warning
(`Cloudflare secrets are not configured; skipping R2 upload`) โดย GitHub Release ยังทำงานตามปกติ

## Smoke test GUI / exe (optional)

ไม่รันใน PR gate — ใช้ตรวจ startup/packaging ก่อนปล่อยรุ่นบน Windows (stdlib เท่านั้น ไม่เพิ่ม dependency):

```bat
python scripts\smoke_test_gui.py --timeout 30 -- python -m trb_converter.gui
python scripts\smoke_test_gui.py --timeout 45 -- dist\TRBConverter\TRBConverter.exe
```

สคริปต์จะเปิด process, รอ top-level window ที่ title มี `PDF -> SKU x Serial CSV / XLSX`
แบบ substring (title จริงมี ` v<version>` ต่อท้าย; เปลี่ยน pattern ได้ด้วย `--title`),
ส่ง `WM_CLOSE`, แล้วรอปิดจนจบ — exit 0 เมื่อปิดสะอาด
ถ้าไม่มีหน้าต่างหรือปิดไม่สำเร็จจะ fail พร้อมบอก timeout/หน้าต่างที่เห็น

หรือรัน workflow `smoke` แบบ manual (`workflow_dispatch`) ซึ่งจะ build installer,
ติดตั้ง silent แบบ per-user, smoke test source GUI + `TRBConverter.exe` ที่ติดตั้งแล้ว,
แล้วถอนการติดตั้งให้อัตโนมัติ

## วิธีใช้

### GUI
ดับเบิ้ลคลิก `scripts\run_gui.bat` แล้วเลือกไฟล์/โฟลเดอร์ PDF -> เลือกโฟลเดอร์ปลายทาง
-> เลือกรูปแบบ CSV หรือ XLSX -> กด "สร้างไฟล์"

หรือรันตรง: `python -m trb_converter.gui` (หรือ `trb-converter-gui` หลัง `pip install -e .`)

- **โฟลเดอร์ปลายทาง**: ช่องพาธเป็น read-only เปลี่ยนได้ผ่านปุ่ม `...` (dialog) เท่านั้น
  ทุกครั้งที่เปิดแอปช่องจะว่าง ต้องกด `...` เลือกโฟลเดอร์ปลายทางก่อน generate
  dialog จะเริ่มที่โฟลเดอร์ล่าสุดที่บันทึกไว้ (`output_dir`) ถ้าไม่มีหรือใช้ไม่ได้จะเริ่มที่
  `Downloads` (ถ้าไม่มีก็ไม่กำหนดโฟลเดอร์เริ่มต้น) และจำโฟลเดอร์ล่าสุดไว้ (`output_dir`)
  ถ้าช่องว่างหรือไม่มีอยู่จริงตอน generate จะแจ้งเตือนและไม่เริ่มทำงาน
- **version**: ชื่อหน้าต่างแสดง `PDF -> SKU x Serial CSV / XLSX v<version>` โดยดึงจาก
  `__version__` ของแพ็กเกจ
- **รูปแบบผลลัพธ์**: ต้องเลือก **CSV หรือ XLSX อย่างใดอย่างหนึ่ง** (radio) ก่อน generate
  ไม่มีค่าเริ่มต้น: ถ้า config ยังไม่มี `format` ที่ใช้ได้ ปุ่มทั้งสองจะแสดงเป็นยังไม่เลือกชัดเจน
  ถ้ามีค่าที่บันทึกไว้ (`format`) จะเลือกให้ในครั้งถัดไป ถ้ายังไม่เลือกจะแจ้งเตือน
  และไม่เริ่มทำงาน — เขียนเฉพาะนามสกุลที่เลือกเท่านั้น
- **ชื่อไฟล์**: ใช้เลข `Request_No.` (`TRB` 15 หลัก) จากเนื้อ PDF
  - ทุกไฟล์มีเลข TRB เดียวกัน (รวม multipart) -> `<TRB>.<ext>`
  - มีหลายเลข TRB -> `merged_<TRB เรียง ascending คั่นด้วย _>.<ext>`
  - ไม่พบเลข TRB: PDF เดียวใช้ชื่อไฟล์ PDF เดิม (ตัด `.pdf`); หลายไฟล์หรือมีไฟล์ที่หาไม่พบ
    อย่างน้อย 1 ไฟล์ -> `merged_<n>files.<ext>`
  - หา TRB ไม่พบ/พบหลายเลขจะแสดง warning ในรายงาน
- **กันชื่อซ้ำ**: ถ้ามีไฟล์ชื่อเดียวกันอยู่แล้วจะเติม `(1)`, `(2)`, ... ต่อท้ายชื่อฐาน
  (`<ชื่อฐาน>(1).csv`, `<ชื่อฐาน>(1).xlsx`)
  โดยไม่ถามยืนยันและไม่เขียนทับไฟล์เดิม รายงานจะแสดงพาธไฟล์ผลลัพธ์จริงหลัง resolve
- **config**: เก็บไว้ใน user config dir (ผ่าน `platformdirs`) เป็น
  `trb-converter/gui_config.json` — Windows `%APPDATA%\trb-converter\gui_config.json`,
  macOS `~/Library/Application Support/trb-converter/gui_config.json`,
  Linux `$XDG_CONFIG_HOME/trb-converter/gui_config.json` (หรือ `~/.config/trb-converter/gui_config.json`)
  โฟลเดอร์จะถูกสร้างอัตโนมัติเมื่อบันทึกครั้งแรก บันทึก `output_dir` (ใช้เป็นโฟลเดอร์เริ่มต้นของ
  dialog เท่านั้น ไม่ prefill ในช่อง), `format` (`"csv"` | `"xlsx"`); config เก่าที่มีคีย์
  `output`/`xlsx`/`long` จะถูกอ่านโดยไม่ crash และ fallback เป็นค่าว่าง (ไม่มีค่าเริ่มต้น) —
  ถ้ามี `output_dir` เดิมที่ใช้ได้จะใช้เป็นโฟลเดอร์เริ่มต้นของ dialog เท่านั้น
  (คีย์ `long` เดิมจะถูกลบทิ้งเมื่อบันทึก config ครั้งถัดไป)
  ถ้ายังไม่มีไฟล์ที่ตำแหน่งใหม่ จะลองอ่าน config เดิมของ `accel-csv` ก่อน
  (Windows `%APPDATA%\accel-csv\gui_config.json`) แล้วจึงอ่าน `gui_config.json` เก่าที่อยู่ข้าง `gui.py`
  (ไฟล์เก่าจะไม่ถูกลบ และการบันทึกครั้งถัดไปเขียนลงตำแหน่งใหม่เสมอ)
  ถ้าบันทึก config ไม่สำเร็จ (เช่น ไม่มีสิทธิ์เขียนหรือดิสก์เต็ม) จะมีคำเตือนขึ้นหน้าจอพร้อม
  พาธและสาเหตุ และมีบรรทัด `WARN` ในรายงาน GUI แต่การสร้างไฟล์ผลลัพธ์ยังทำงานต่อจนจบ

หมายเหตุ: เปิดใหม่รายการไฟล์เริ่มว่าง (ไม่ค้างไฟล์เก่า)

ปุ่ม "เปิดโฟลเดอร์ผลลัพธ์" จะเปิดโฟลเดอร์ของไฟล์ผลลัพธ์ล่าสุด ถ้ายังไม่มีจะเปิดโฟลเดอร์
ที่เลือกไว้ (หรือ `Downloads`) ถ้าโฟลเดอร์หายหรือเปิดไม่ได้จะมีข้อความแจ้งแทนการเงียบ

- **ตรวจไฟล์ก่อนประมวลผล (preflight)**: ก่อน parse แต่ละไฟล์จะตรวจว่าไฟล์มีอยู่/อ่านได้,
  เป็น PDF จริง, ไม่เสีย, ไม่ถูกเข้ารหัส และมีข้อมูล Product Code / Serial
  ถ้าไม่ผ่านจะข้ามไฟล์นั้นพร้อมข้อความไทยที่อ่านเข้าใจง่ายและมีชื่อไฟล์ (ไม่ใช่ exception ดิบ)
  แยกเป็นไฟล์เสีย/อ่านไม่ได้, ต้องรหัสผ่าน, ไม่ใช่ไฟล์ PDF ใบโอนสินค้า,
  และอ่านได้ 0 รายการ — ไฟล์ที่ดีในชุดเดียวกันยังประมวลผลต่อได้ปกติ;
  ถ้าไม่มีไฟล์ใดอ่านสำเร็จเลย GUI จะแสดงสถานะข้อผิดพลาดพร้อมรายการ ERR และไม่เขียนไฟล์ผลลัพธ์ว่าง
- **ตรวจสอบข้อมูลหลัง parse (warnings)**: ระบบเก็บคำเตือนต่อไฟล์ไว้ในรายงานและแสดงเป็น
  บรรทัด `WARN <ชื่อไฟล์>: ...` โดยไม่หยุดการสร้าง CSV/XLSX:
  - SKU ที่มี Product Code แต่ไม่พบ serial เลย (`ไม่พบ serial`)
  - จำนวน serial (หลัง dedup ภายในไฟล์) ไม่ตรงกับคอลัมน์ Ship ใน PDF (`ขาด N` / `เกิน N`)
    — ถ้าอ่านค่า Ship ไม่ได้หรือไม่มีค่าจะข้ามการตรวจข้อนี้
  - token ในคอลัมน์ serial ที่ถูกตัดเพราะสั้นกว่า 4 ตัวหรือมีอักขระที่ไม่ใช่ `A-Z a-z 0-9 -`
    (ระบุหน้า, SKU และ token ดิบ)
- **โหมดวินิจฉัย (dry-run)**: ติ๊กช่อง "โหมดวินิจฉัย (dry-run — ไม่เขียนไฟล์)" ใน GUI
  แล้วกด "สร้างไฟล์" ได้โดยไม่ต้องเลือกโฟลเดอร์ปลายทางหรือรูปแบบผลลัพธ์
  ระบบจะ **ไม่เขียนไฟล์และไม่บันทึก config** แต่แสดงผลวินิจฉัยแยกจาก `ERR` เป็นบรรทัด `DIAG ...`:
  - รายหน้า: จำนวนคำ, products/serials ที่ parse ได้, จำนวน candidate ของ
    Product Code / Serial marker / serial token พร้อมช่วง x0 (min-max) และตัวอย่างสูงสุด 5 รายการ
    (`[นอกช่วง]` หมายถึง x0 อยู่นอกช่วงที่ parser รับ)
  - หน้าไม่มีข้อความ (อาจเป็นไฟล์สแกน):
    `DIAG <ไฟล์>: หน้า N: ไม่พบข้อความใน PDF (อาจเป็นไฟล์สแกน)`
  - สรุปต่อไฟล์ (หน้า, products, serials, จำนวน warnings) และสรุปทั้ง batch
    (ไฟล์สำเร็จ/ล้มเหลว, หน้า, products, serials, จำนวน warnings/errors); รายละเอียด warning/error
    แสดงเป็นบรรทัด `WARN ...` / `ERR ...` แยกจาก `DIAG`
  - ไฟล์ที่ preflight ไม่ผ่านหรือไฟล์เสียยังแสดงเป็น `ERR` และข้ามโดยไม่หยุดทั้ง batch;
    ไฟล์ที่ parse ได้ 0 รายการยังมี `DIAG` ของหน้าให้ดูว่าพิกัดหรือข้อความตรงไหนผิด
  - การ parse ปกติ (ไม่ได้ติ๊กโหมดวินิจฉัย) ไม่เปลี่ยนผลลัพธ์หรือ warning เดิม

### Python API (โหมดวินิจฉัย)
```python
from trb_converter.model import diagnose_many, format_diagnostic_report

report = diagnose_many([r"a.pdf", r"b.pdf"])
lines = format_diagnostic_report(report)
lines += [f"WARN {warning}" for warning in report["warnings"]]
lines += [f"ERR {name}: {message}" for name, message in report["errors"]]
print("\n".join(lines))
```
- `diagnose_many(paths, progress=None)` ไม่เขียนไฟล์; คืน report ที่มี
  `diagnostics`, `files_ok`, `files_failed`, `pages`, `products`, `serials`, `warnings`, `errors`
- `trb_converter.parser.diagnose_pdf(path)` คืน dict ต่อไฟล์ (มี `pages`, `products`, `serials`, `warnings`)
  และ `diagnose_page_words(words, state=None)` คืนสถิติ candidate ต่อหน้า
- `diagnose_many` ใช้ preflight/การแยกไฟล์เสียแบบเดียวกับ `parse_many` และรายงาน `errors`
  เป็น `(ชื่อไฟล์, ข้อความ)` เหมือนเดิม; ไฟล์ที่อ่านได้ 0 รายการยังถูกเก็บ diagnostic ไว้ให้ดู

## เทส
ไฟล์ PDF จริงที่ใช้เทสต์ **ไม่ได้อยู่ใน repo** — เป็นเอกสารของบริษัท จึงถูก gitignore
(`tests/fixtures/*.pdf`, `tests/fixtures_extra/*.pdf`) โฟลเดอร์ `tests/fixtures/` และ
`tests/fixtures_extra/` ใน repo จึงมีแค่ README/ baseline JSON ไม่มี PDF

ลิงก์ไฟล์ PDF ชุดเทสต์ (core + extended): https://drive.google.com/drive/folders/1Tjk6v2V9Kw6L_0GdsYR1uc3JzNFQRDf6
— ต้อง login Google Drive ก่อน; ถ้าเปิดแล้วไม่มีสิทธิ์ ให้ขอสิทธิ์จากเจ้าของ repo

การแบ่งชุด PDF:
- **core 31 ไฟล์** ใน `tests/fixtures/` — ชุดอ้างอิงหลัก (24 ไฟล์เดิม + 7 ไฟล์ cross-page
  ที่คัดจากชุดขยาย) ใช้กับ integration/GUI end-to-end
- **extended corpus 63 ไฟล์** ใน `tests/fixtures_extra/` — ชุดสำรองสำหรับดูเคสเพิ่มเติมแบบ
  optional; `tests/test_fixtures_extra.py` จะ skip อัตโนมัติถ้าไม่มีไฟล์ในโฟลเดอร์นั้น
  หรือถ้าไม่ได้ตั้ง `RUN_EXTENDED_FIXTURES=1` — เมื่อสั่งรัน จะเทียบกับ
  `tests/fixtures_extra_baseline.json`

ผลคือ: เทสต์ที่ต้องอ่าน PDF จริง (golden, baseline รายไฟล์, batch รวมทั้งชุด, GUI
end-to-end) จะ **skip อัตโนมัติ** เมื่อยังไม่มีไฟล์เลย ถ้ามีไฟล์แล้วเทสต์จะรัน — แต่ต้อง
**ครบ 31 ไฟล์จึงจะผ่าน** (ขาดไฟล์ไหน เทสต์ของไฟล์นั้นกับยอดรวมจะ fail)
บน GitHub CI จึงเห็นเป็น skipped ไม่ใช่ fail ส่วนเทสต์อื่น (~210 เทสต์) ที่ไม่ได้อ่าน PDF
จะรันทุกเครื่อง (ยกเว้นชุด GUI ถ้าเครื่องไม่มี display/Tcl)

วิธีเตรียมไฟล์ให้ครบ + ตาราง baseline ของชุดอ้างอิง (products/serials รายไฟล์)
ดูที่ [`tests/fixtures/README.md`](tests/fixtures/README.md)

```
python -m pytest -q
```
- ไม่มี PDF: 210 passed / 37 skipped — มี core 31 ไฟล์: 246 passed / 1 skipped
  — ตั้ง `RUN_EXTENDED_FIXTURES=1` และมี extended corpus: 247 passed
  (เครื่องที่ไม่มี display/Tcl จะ skip เทสต์ GUI เพิ่ม)
- ตัวเลข baseline ทั้งชุดอยู่ใน `tests/fixtures/README.md` ที่เดียว (รวมกติกาการคัดไฟล์เข้า core
  และ extended corpus)
- เทสต์ unit (layout คำสังเคราะห์ รวม shifted layout / หน้าเปล่า / scanned / mixed batch ของโหมดวินิจฉัย), fuzz, writer/gui/model
- CI รัน 2 job: `test` (ติดตั้ง `requirements.txt` ตามปกติ) และ `without-openpyxl`
  (ถอน `openpyxl` แล้วรัน suite ทั้งชุด — เทสต์ที่ต้องใช้ openpyxl จะ skip
  ส่วน `test_write_xlsx_without_openpyxl` ยังรันและยืนยันข้อความ error)
- GUI (`tests/test_gui.py`) ทดสอบแบบ widget จริง headless (window ถูกซ่อน):
  เปิด App จริง, ชื่อหน้าต่างแสดง version จาก `__version__`,
  ช่องโฟลเดอร์ read-only เปลี่ยนผ่าน dialog, บังคับเลือกรูปแบบ,
  เขียน CSV/XLSX ตามที่เลือก, กันชื่อซ้ำด้วย `(1)`/`(2)` โดยไม่ถามทับ,
  รัน generate() จนจบผ่าน mainloop() จริง (worker thread จริง), error path ของ generate
  (สถานะผิดพลาด, ปุ่มกลับมาใช้ได้, `_last_output` ไม่ถูกตั้ง), progress ต่อไฟล์,
  เลือกไฟล์/โฟลเดอร์ผ่าน dialog (เลือก + ยกเลิก), กัน generate ซ้ำขณะ busy,
  edge case ของ `pick_output_dir`/`build_base_name`/`resolve_output_paths`/`_refresh_list`,
  โหมดวินิจฉัย (ข้าม validation ของโฟลเดอร์/รูปแบบ, ไม่เขียนไฟล์/ไม่บันทึก config, แสดง `DIAG`/`WARN`/`ERR`,
  ไม่ตั้ง `_last_output`, error path ของ worker),
  และเรียก main()/รันโมดูลเป็น `__main__` ยืนยันเปิดได้ไม่ crash — ถ้าเครื่องไม่มี display/Tcl จะ skip ทั้งไฟล์อัตโนมัติ

## คุณภาพโค้ด + รายงานเทสต์
รันทั้งหมดทีเดียว (lint -> compileall -> pytest พร้อม gen report):
```
scripts\run_tests.bat
```
ผลลัพธ์:
- `reports/junit.xml` (JUnit XML)
- `reports/test_report.html` (HTML รายงาน)
- `reports/coverage_html/` (branch coverage ของ `src/trb_converter/parser.py` + `src/trb_converter/model.py`)

เทียบเท่ากับคำสั่ง manual:
```
python -m ruff check .
python -m ruff format --check .
python -m compileall -q src tests
python -m pytest --junitxml=reports\junit.xml --cov=trb_converter.parser --cov=trb_converter.model --cov-branch --cov-report=term-missing --cov-report=html:reports\coverage_html --html=reports\test_report.html
```

### Coverage baseline (วัดเมื่อ 2026-12-17, Python 3.12.10, pytest 8.4.2, pytest-cov 7.1.0, coverage.py 7.18.0 ที่ pip resolve ได้ในวันนั้น)

ค่าที่วัดบนเครื่องที่ **ไม่มี PDF fixture** (เงื่อนไขเดียวกับ CI: 210 passed / 37 skipped) —
coverage ครอบเฉพาะ `trb_converter.parser` + `trb_converter.model` แบบ branch:

| module | Stmts | Miss | Branch | BrPart | Cover |
| --- | ---: | ---: | ---: | ---: | ---: |
| `model.py` | 185 | 4 | 54 | 1 | 98% |
| `parser.py` | 257 | 0 | 130 | 0 | 100% |
| **TOTAL** | **442** | **4** | **184** | **1** | **99%** |

ถ้ามี PDF fixture ครบ 31 ไฟล์ (246 passed / 1 skipped) เทสต์ integration จะรันเพิ่ม
(ตั้ง `RUN_EXTENDED_FIXTURES=1` และมี extended corpus จะเพิ่มอีก 1 เทสต์เป็น 247 passed)

- **ยังไม่ตั้ง `fail_under`** — เพราะเทสต์ที่ต้องใช้ PDF จะ skip เมื่อไม่มีไฟล์ ทำให้ coverage
  ต่ำกว่าเครื่องที่มีไฟล์จริง (parser ขาดลูปอ่าน PDF) การตั้งเกณฑ์จึงต้องรอให้มี PDF ครบ 31 ไฟล์
  และ skip = 0 ก่อน (หรือแยก job ที่รันกับ PDF จริง)
- CLI (`src/trb_converter/cli.py` / `app.py`) ถูกถอดออกแล้วใน #34 จึงไม่มีการวัด coverage ของ CLI;
  ถ้าเพิ่ม CLI กลับมาในอนาคตต้องวัดด้วย coverage แบบ subprocess (เช่น `COVERAGE_PROCESS_START`)

ถ้าเครื่องเขียน temp ปกติไม่ได้ (เช่น sandbox ที่ `Temp\pytest-of-<user>` ถูกปฏิเสธสิทธิ์)
ให้ส่งโฟลเดอร์ที่เขียนได้เป็น argument — สคริปต์จะเติม `--basetemp` ให้ pytest:
```
scripts\run_tests.bat "C:\Temp\pytest base"
```
หรือตั้ง `set "PYTEST_BASETEMP=C:\Temp\pytest base"` แล้วรัน `scripts\run_tests.bat`
ถ้าใส่ทั้งคู่ argument ชนะ env var; ไม่ใส่ทั้งสองอย่าง = ใช้ temp default ของ OS (พฤติกรรมเดิม)

path มีช่องว่างให้ใส่ quote เสมอ สคริปต์ตัด backslash ท้ายให้เองและแปลงเป็น absolute path
ส่ง root ของไดรฟ์หรือแชร์ (เช่น `C:\`) ไม่ได้ — สคริปต์จะปฏิเสธและ exit 2
โฟลเดอร์ basetemp ควรเป็นที่ว่างสำหรับงานชั่วคราว — pytest จะล้างและสร้างใหม่ทุกครั้งที่รัน

ต้องการ install ตัวแพ็กเกจ + dev dependencies:
`pip install -e ".[dev]"`
(ruff, pytest, pytest-cov + coverage, pytest-html + pytest-metadata)
หรือใช้ไฟล์ requirements เหมือนเดิม: `pip install -r requirements.txt -r requirements-dev.txt`
(CI ใช้ไฟล์นี้ — ต้องตรงกับ `pyproject.toml` `[project]` / `[project.optional-dependencies]`)

dev dependencies ถูก **pin version แน่นอน** เพื่อให้เครื่อง dev กับ CI ได้ชุดเดียวกัน
(`requirements.txt` และ `pyproject.toml` ก็ pin แบบเดียวกัน) — pin เฉพาะ dependency ทางตรงที่มีผลกับผลเทสต์
ส่วน dependency ของ dependency (coverage, pytest-metadata, pluggy, jinja2, packaging)
ยังขยับได้ตามที่ pip resolve ถ้าจะ pin พวกนี้เพิ่ม ต้องเช็ค `Requires-Python` ด้วย
เช่น `coverage` 7.11 ขึ้นไปต้องการ Python 3.10 และ 7.17 ขึ้นไปต้องการ 3.11
ดังนั้น floor ของโปรเจกต์คือ Python 3.12 (ตาม `pyproject.toml`) จึงไม่ติดข้อจำกัดเหล่านี้

เวลาจะอัปเดต:

1. `pip install -U ruff pytest pytest-cov pytest-html` บนเครื่อง dev
2. เช็คว่า version ใหม่ยังรองรับ Python 3.12 ตาม `pyproject.toml` หรือไม่ — ถ้าเป็น major
   bump ที่ทิ้ง 3.12 ให้แยก PR (แก้ `requires-python` พร้อมกัน ไม่ใช่แอบ bump เงียบ ๆ)
3. `python -m pip show ruff pytest pytest-cov pytest-html`
   แล้วแก้เลขใน `requirements-dev.txt` และ `pyproject.toml` (`[project.optional-dependencies]`)
   ให้ตรงกัน (แก้ด้วยมือ ไม่ใช้ `pip freeze` เพราะจะติดตัวที่ไม่ได้ตั้งใจ)
4. รัน `scripts\run_tests.bat` ให้ผ่าน
5. push แล้วรอ CI เขียว — ถ้า plugin ใหม่ทำเทสต์พัง ให้ลด version กลับ ไม่ใช่แก้เทสต์ให้ผ่าน

## หมายเหตุ
- อ่านได้เฉพาะ PDF รูปแบบใบโอนสินค้า (ตารางที่วาดด้วย rects/curves,
  วาดด้วยตำแหน่ง x: Product Code ที่ x~54, serial เริ่มที่ x>=85 หลังคำว่า Serial)
- ไฟล์หลายไฟล์ที่มี Request_No. เดียวกัน (เช่น -Tranfer, (1), (2)) จะ dedup กัน
  ให้ key = (SKU, serial) — serial เดียวกันไม่เข้ารวม 2 ครั้ง
- CSV เขียนด้วย UTF-8 with BOM เพื่อเปิดใน Excel เป็นภาษาไทยได้ปกติ
- serial ที่สั้นเกินไป/ผิดรูปแบบจะถูกตัดออกพร้อม warning บอกหน้า/SKU/token ดิบ (ไม่ตัดเงียบ);
  ถ้าสินค้าตัวไหนไม่มี serial จะเหลือคอลัมน์ว่างพร้อม warning
- จำนวน serial ต่อ SKU ถูกเทียบกับคอลัมน์ Ship ใน PDF (หลัง dedup ภายในไฟล์) —
  ถ้าไม่ตรงจะมี warning `ขาด`/`เกิน`; ถ้าอ่าน Ship ไม่ได้จะข้ามการตรวจ
- product/serial ที่ค้างอยู่ท้ายหน้าจะต่อเนื่องข้ามหน้าได้ และแถว table header
  ที่ซ้ำทุกหน้าจะถูกข้ามไม่ให้ปนเป็น serial

## โครงสร้าง
- `src/trb_converter/parser.py` — อ่าน PDF, จับคู่ product + serial จากพิกัดคำ
- `src/trb_converter/model.py` — รวมไฟล์, dedup, สร้าง matrix, เขียน CSV / xlsx
- `src/trb_converter/gui.py` — Desktop GUI (tkinter) (`python -m trb_converter.gui`, entry point `trb-converter-gui`)
- `assets/icon.ico` / `assets/icon.png` / `assets/icon.svg` — app icon (`.ico` หลายขนาด 16–256 px)
- `packaging/trb_converter.spec` — PyInstaller onedir (`TRBConverter.exe`)
- `packaging/installer.iss` — Inno Setup per-user installer
- `scripts/build_installer.py` — build payload + installer ในคำสั่งเดียว
- `scripts/smoke_test_gui.py` — smoke test เปิด GUI/exe รอหน้าต่างแล้วปิด (optional)
- `requirements-build.txt` — build dependency (PyInstaller)
- `tests/` — unit, property/fuzz, integration (integration ต้องมี PDF ใน `tests/fixtures/`;
  ส่วนเกินแบบ optional ดูใน `tests/fixtures_extra/` — วิธีเตรียมและกติกาดู
  [`tests/fixtures/README.md`](tests/fixtures/README.md))
- `scripts/run_tests.bat` — lint + compileall + pytest พร้อม gen รายงาน
- `scripts/run_gui.bat` — เปิด GUI (ดับเบิ้ลคลิกได้)
- `pyproject.toml` — แพ็กเกจ (src layout), dependencies, entry point, config ของ ruff/pytest
- `.github/workflows/tests.yml` — CI: รัน test gate อัตโนมัติเมื่อ push/PR
- `.github/workflows/release.yml` — CI: build Windows installer เมื่อ push tag `v*` (แนบ GitHub Release
  + อัปโหลด Cloudflare R2 เป็น URL ถาวร) หรือ manual (`workflow_dispatch` ได้ artifact)
- `.github/workflows/smoke.yml` — CI: manual smoke test source GUI + installed exe (ไม่ใช่ PR gate)

## License
MIT — ดูรายละเอียดใน [LICENSE](LICENSE)