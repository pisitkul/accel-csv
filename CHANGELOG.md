# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - unreleased

First release — converts stock-transfer PDFs (`TRB*.pdf`) into a SKU × Serial matrix (CSV/XLSX).
*(release แรก — แปลง PDF ใบโอนเป็นตาราง SKU × Serial ส่งออก CSV/XLSX)*

### Added
- **GUI** — pick PDFs/folders, choose output folder + CSV/Excel format, progress bar, remembers settings *(เลือกไฟล์ เลือกโฟลเดอร์ผลลัพธ์ เลือกรูปแบบ จำค่าที่ตั้งไว้)*
- **XLSX output**; CSV is UTF-8 so Thai text stays intact *(เปิดใน Excel ได้ทันที CSV ไทยไม่เพี้ยน)*
- **Windows installer (per-user)** — no Python needed; Start Menu shortcuts; uninstall via Settings *(ไม่ต้องมี Python ถอนได้จาก Settings)*
- **Auto-publish on tag `v*`** — GitHub Release + Cloudflare R2 (`-latest.exe` + versioned file) *(push tag แล้วปล่อย installer อัตโนมัติ)*
- **Diagnostic dry-run** — preview products/serials before exporting *(ตรวจก่อน export จริง)*
- **Preflight checks** — readable errors for unreadable / non-transfer PDFs *(แจ้ง error อ่านรู้เรื่อง)*
- **Validation warnings** — suspicious serials, Ship mismatches *(เตือน serial / จำนวนไม่ตรง Ship)*
- **Output named by TRB number** (Request_No.) *(ตั้งชื่อผลลัพธ์ตามเลข TRB)*
- **User-level config** in `%APPDATA%\trb-converter`, with legacy fallback *(config อยู่ในโฟลเดอร์ผู้ใช้ อ่านของเดิมได้)*
- **Friendly openpyxl hint** *(บอกวิธีแก้ตรง ๆ)*

### Changed
- Renamed **accel-csv → TRB Converter**; GUI title shows version *(เปลี่ยนชื่อ + แสดง version)*
- **Python 3.12+** required (installer doesn't need Python) *(Python 3.12+)*
- `src/` layout; version derived dynamically from `__version__`
- **GUI output folder and format require explicit choice** — destination folder starts empty and must be chosen via `...`; no default format (choose CSV or XLSX explicitly); the last-used folder is remembered only as the dialog starting point *(ต้องเลือกโฟลเดอร์ปลายทางและรูปแบบเอง ไม่มีค่าเริ่มต้น)*
- Removed old CLI and long-list output — use GUI/Python API *(ถอด CLI ใช้ GUI/API แทน)*

### Fixed
- Cross-page serials now counted in full (issue #1) *(serial ข้ามหน้าครบแล้ว)*
- "Open output folder" opens the right folder *(เปิดโฟลเดอร์ผลลัพธ์ถูกต้อง)*
- `run_gui.bat` / `run_tests.bat` exit-code fixes

*Internal changes (CI jobs, fixture baselines) — see Full Changelog below. (งาน internal ดู Full Changelog)*
