# Contributing / Workflow

เอกสารนี้กำหนดวิธีทำงานร่วมกันของโปรเจกต์ **accel-csv** (branch, commit, PR, merge, release)
เป้าหมายคือให้ประวัติใน git อ่านรู้เรื่อง และให้ `main` อยู่ในสภาพที่พร้อมใช้งานเสมอ

## โครงสร้าง branch

```
main                  ← release เท่านั้น (merge จาก development + tag)
  └─ development      ← integration: รวมงานที่ CI เขียวและ review ผ่าน
        └─ <type>/<slug>   ← งานทีละชิ้น (branch ชั่วคราว)
```

| branch | บทบาท | ใครเขียน |
| --- | --- | --- |
| `main` | สภาพพร้อมใช้/ปล่อยรุ่น — ห้าม commit ตรง | merge จาก `development` เท่านั้น |
| `development` | รวมงานทั้งหมดก่อนปล่อย — default target ของ PR | merge จาก branch งาน |
| `<type>/<slug>` | งาน 1 ชิ้น (1 issue) | ผู้พัฒนา/agent |

- แตก branch งานจาก `development` เสมอ (ไม่ใช่จาก `main`)
- 1 issue = 1 branch = 1 PR — ถ้างานใหญ่ให้แตก issue ย่อย
- ชื่อ branch: `<type>/<slug>` ตัวพิมพ์เล็ก คั่นด้วย `-` เช่น
  `fix/serial-cross-page`, `docs/fixture-guide`, `chore/pin-dev-deps`, `ci/basetemp-flag`
- `type` ใช้ชุดเดียวกับ commit: `feat`, `fix`, `docs`, `test`, `chore`, `ci`, `refactor`, `perf`

## ลำดับการทำงาน

1. **เปิด issue** (ใช้ template ใน `.github/ISSUE_TEMPLATE/`) ระบุปัญหา + เกณฑ์เสร็จ
   - `bug_report` — พฤติกรรมผิด
   - `documentation` — เอกสารผิด/ขาด
   - `feature request` — ความสามารถใหม่
   - blank issue — งาน `chore` / `ci` / `test`
   - ใส่ label ให้ตรงประเภท และผูก milestone ถ้ามี
2. **แตก branch** จาก `development`
   ```sh
   git switch development && git pull
   git switch -c fix/serial-cross-page
   ```
3. **แก้ + commit** แบบ Conventional Commits (หัวข้อภาษาอังกฤษ สั้น ไม่เกิน ~50 ตัวอักษร)
   ```
   <type>(<scope>): <subject>

   <body: อธิบายว่าทำไม ไม่ใช่ไล่ diff>

   Refs #12
   ```
   - stage เฉพาะไฟล์ที่เกี่ยว — ห้าม `git add .` ก่อนดู `git diff`
   - 1 commit = 1 หน่วยเหตุผลที่ revert ได้ด้วยตัวเอง
4. **รัน gate ในเครื่อง** (ต้องผ่านก่อน push)
   ```sh
   python -m ruff check .
   python -m ruff format --check .
   python -m pytest -q
   ```
   หรือ `scripts\run_tests.bat` (ได้ report ที่ `reports/` ด้วย)
   - ถ้าอยู่ใน environment ที่เขียน temp ปกติไม่ได้ ให้เติม
     `--basetemp=<โฟลเดอร์ที่เขียนได้>` ตอนเรียก pytest หรือส่งโฟลเดอร์เป็น argument
     ให้สคริปต์: `scripts\run_tests.bat "<โฟลเดอร์>"` หรือ `set "PYTEST_BASETEMP=<โฟลเดอร์>"`
     (ใส่ quote เมื่อ path มีช่องว่าง; ถ้าให้ทั้ง argument และ env var — argument ชนะ)
5. **push + เปิด PR เข้า `development`** (PR body เติมตาม `.github/PULL_REQUEST_TEMPLATE.md`)
   - ระบุ `Closes #<issue>` หรือ `Refs #<issue>` ใน description
   - `Closes #<issue>` **ไม่ปิด issue ให้** เมื่อ base เป็น `development` — GitHub ปิดอัตโนมัติ
     เฉพาะ PR ที่ merge เข้า default branch (`main`) เท่านั้น คำนี้จึงเป็นแค่การเชื่อมโยงว่าตรงกับ
     issue ไหน ตัวปิดงานคือข้อ 7
   - CI (`windows-latest`) รัน 2 jobs และต้องเขียวทั้งคู่:
     `test` (ruff + format + compileall + pytest) และ `without-openpyxl`
     (ถอน openpyxl แล้วรัน pytest ทั้งชุด)
6. **review + merge** — เจ้าของ repo เป็นผู้กด merge เท่านั้น (ผู้พัฒนา/agent ทำถึงขั้นเปิด PR)
7. **ปิด issue ด้วยมือ** ทันทีที่ merge commit ขึ้น `development`
   (เจ้าของ repo หรือคนที่ merge เป็นคนทำ — agent ไม่ปิดเอง)
   ```sh
   gh issue close <n> --reason completed --comment "งานเข้า development แล้วผ่าน PR #<pr> (merge commit <sha>)"
   ```
   - เขียนเป็นบรรทัดเดียวเพื่อ copy ไป cmd/PowerShell ได้ (`\` ต่อบรรทัดใช้ได้เฉพาะ sh/bash)
   - ใส่ comment อ้าง PR + merge commit เสมอ เพื่อให้ย้อนได้ว่างานไหนปิด issue ไหน
   - ถ้างานยังไม่ครบเกณฑ์ ให้ comment ว่าเหลืออะไรแล้ว**ไม่ต้องปิด** (หรือเปิด issue ใหม่สำหรับส่วนที่เหลือ)
   - ถ้าลืมปิด issue จะค้างอยู่ทั้งที่งานเสร็จ ทำให้ milestone และ checklist ตอน release ไม่ตรงกับความจริง
8. **ลบ branch งาน** หลัง merge

## Merge policy

| PR | วิธี merge | เหตุผล |
| --- | --- | --- |
| `<type>/…` → `development` | **Merge commit** (ปกติ) | เก็บ commit ย่อยของงานไว้ ไล่ที่มาได้ |
| `development` → `main` | **Squash merge** | `main` ได้ 1 commit ต่อ 1 release อ่านง่าย |

- merge เข้า `development` ไม่ปิด issue อัตโนมัติ (`Closes #N` ทำงานเฉพาะ base เป็น `main`)
  ⇒ เจ้าของ repo หรือคนที่ merge ต้องปิด issue เองตามข้อ 7 ของลำดับการทำงาน
- ห้าม merge `development` → `main` เมื่อ CI แดง หรือยังมี issue ใน milestone ที่ค้าง
- `main` ไม่รับ commit ตรงทุกกรณี (hotfix ก็ให้เข้า `development` แล้วรวมรอบ release)

## Release

1. อัปเดต `__version__` ใน `src/trb_converter/__init__.py` (pyproject.toml อ่าน version
   แบบ dynamic จากตรงนั้น) และเพิ่มหมวดเวอร์ชันใหม่ใน `CHANGELOG.md`
   (แก้ `unreleased` เป็นวันที่ tag จริง)
2. เปิด PR `development` → `main` แล้ว squash merge
3. `git tag vX.Y.Z` ที่ commit บน `main` แล้ว push tag
   — tag ต้องตรงกับ `__version__` ใน `src/trb_converter/__init__.py`; workflow
   `.github/workflows/release.yml` จะ build `TRBConverter-Setup-X.Y.Z.exe`, แนบเข้า GitHub Release
   และอัปโหลดขึ้น Cloudflare R2 (`TRBConverter-Setup-X.Y.Z.exe` + `TRBConverter-Setup-latest.exe`)
   — ต้องตั้งค่า Cloudflare ตาม README หัวข้อ Cloudflare R2 ก่อน; ถ้ายังไม่มี secrets
   workflow จะข้ามขั้น R2 พร้อม warning โดย release ยังทำงานปกติ
4. workflow จะสร้าง GitHub Release ด้วย `--generate-notes` — ให้เจ้าของ repo แก้ release
   description โดยคัดลอกข้อความหมวดของเวอร์ชันนั้นจาก `CHANGELOG.md` มาแทน
   (ห้ามเขียนฟรีฟอร์ม): `CHANGELOG.md` เป็น source of truth ของ release notes
5. รัน smoke test แบบ optional ก่อน/หลัง release (ไม่ใช่ PR gate) — อย่างน้อย
   `python scripts\smoke_test_gui.py --timeout 30 -- python -m trb_converter.gui`
   และถ้ามี payload: `python scripts\smoke_test_gui.py --timeout 45 -- dist\TRBConverter\TRBConverter.exe`
   หรือ trigger workflow `smoke` (`workflow_dispatch`) ซึ่ง build installer, ติดตั้ง silent,
   smoke test ทั้ง source GUI และ exe ที่ติดตั้ง แล้วถอนการติดตั้ง
6. ตรวจว่า CI บน `main` เขียว, release workflow สำเร็จ, ดาวน์โหลด artifact/installer ได้
   และดาวน์โหลด report ได้; ถ้าตั้งค่า Cloudflare แล้ว ให้ตรวจว่า URL ถาวร
   (`TRBConverter-Setup-latest.exe`) และ URL ตามเวอร์ชันดาวน์โหลดได้ทั้งคู่

## Definition of Done (ใช้ร่วมกับเกณฑ์เสร็จใน issue)

- [ ] พฤติกรรมตรงตามเกณฑ์เสร็จใน issue
- [ ] มีเทสต์ครอบ (หรืออธิบายเหตุผลที่ไม่มี)
- [ ] `ruff check` + `ruff format --check` + `pytest` ผ่าน
- [ ] เอกสารอัปเดตเมื่อคำสั่ง/พฤติกรรมเปลี่ยน
- [ ] PR ผูกกับ issue และ target เป็น `development`

## ข้อห้าม

- ห้าม commit ไฟล์ PDF ใบโอน (`tests/fixtures/*.pdf`) หรือ CSV ผลลัพธ์ — เป็นข้อมูลบริษัท
- ห้าม commit secret / token / config เครื่องตัวเอง (`gui_config.json`)
- ห้าม `git push --force`, `git reset --hard`, `git clean -fd` บน branch ที่แชร์แล้ว โดยไม่แจ้งเจ้าของ repo

## หมายเหตุเรื่อง PDF fixture

เทสต์ที่ต้องใช้ PDF จริงจะ **skip** อัตโนมัติเมื่อ `tests/fixtures/TRB*.pdf` ไม่มีอยู่
(รายละเอียดวิธีเตรียมไฟล์อยู่ใน `tests/fixtures/README.md`)
ดังนั้น PR ที่แตะ `src/trb_converter/parser.py` ควรแจ้งใน description ว่าผู้เขียนได้รันเทสต์ชุด PDF จริงหรือไม่
