"""tkinter GUI: pick PDFs -> generate a SKU x Serial CSV or XLSX."""

from __future__ import annotations

import contextlib
import gc
import json
import os
import sys
import threading
import tkinter as tk
from collections.abc import Callable
from tkinter import filedialog, messagebox, ttk

from platformdirs import user_config_dir

from . import __version__
from .model import (
    build_matrix,
    diagnose_many,
    extract_trb,
    format_diagnostic_report,
    get_downloads_dir,
    merge,
    parse_many,
    write_csv,
    write_xlsx,
)

# appauthor=False avoids a duplicated app name on Windows; roaming=True maps to %APPDATA%.
CONFIG_PATH = os.path.join(user_config_dir("trb-converter", appauthor=False, roaming=True), "gui_config.json")
PREVIOUS_CONFIG_PATH = os.path.join(user_config_dir("accel-csv", appauthor=False, roaming=True), "gui_config.json")
LEGACY_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gui_config.json")


def _resource_base():
    """Return the folder that contains bundled resources (repo root or PyInstaller _MEIPASS)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return meipass
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


ICON_PATH = os.path.join(_resource_base(), "assets", "icon.ico")


def apply_window_icon(root, icon_path=None):
    """Apply the app icon to a Tk root; return False when it cannot be applied."""
    path = ICON_PATH if icon_path is None else icon_path
    try:
        if os.path.exists(path):
            root.iconbitmap(default=path)
            return True
    except Exception:
        # Missing/invalid icons (or platforms without .ico support) must not block startup.
        pass
    return False


VALID_FORMATS = ("csv", "xlsx")
WINDOW_TITLE = f"PDF -> SKU x Serial CSV / XLSX v{__version__}"


def load_config():
    path = CONFIG_PATH
    for candidate in (PREVIOUS_CONFIG_PATH, LEGACY_CONFIG_PATH):
        if os.path.exists(path):
            break
        if os.path.exists(candidate):
            path = candidate
            break
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def save_config(cfg, *, on_error: Callable[[str], None] | None = None) -> bool:
    try:
        parent = os.path.dirname(os.path.abspath(CONFIG_PATH))
        os.makedirs(parent, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as handle:
            json.dump(cfg, handle, ensure_ascii=False, indent=2)
    except Exception as exc:
        if on_error is not None:
            with contextlib.suppress(Exception):
                on_error(f"{CONFIG_PATH}: {exc}")
        return False
    return True


def scan_pdf_files(path):
    """Return TRB*.pdf file paths under a folder, sorted."""
    return [
        os.path.join(path, name)
        for name in sorted(os.listdir(path))
        if name.lower().startswith("trb") and name.lower().endswith(".pdf")
    ]


def config_format(cfg):
    """Return saved output format, or '' when unset/invalid (old keys ignored)."""
    value = cfg.get("format")
    return value if value in VALID_FORMATS else ""


def _extract_trb_or_none(path):
    try:
        return extract_trb(path)
    except Exception:
        return None


def build_base_name(paths, trb_map):
    """Choose the output base filename from path -> TRB mapping.

    Returns (base_name, warnings).
    """
    if not paths:
        return "", []

    missing = [path for path in paths if not trb_map.get(path)]
    found = sorted({trb_map[path] for path in paths if trb_map.get(path)})
    warnings = []

    if missing:
        names = ", ".join(os.path.basename(path) for path in missing)
        if len(paths) == 1:
            basename = os.path.basename(paths[0])
            if basename.lower().endswith(".pdf"):
                basename = basename[:-4]
            warnings.append(f"ไม่พบเลข TRB ในไฟล์ {names} — ใช้ชื่อไฟล์ PDF แทน")
            return basename, warnings
        warnings.append(f"ไม่พบเลข TRB ในไฟล์: {names} — ใช้ merged_{len(paths)}files")
        return f"merged_{len(paths)}files", warnings

    if len(found) == 1:
        return found[0], warnings
    warnings.append(f"พบเลข TRB หลายเลข: {', '.join(found)}")
    return "merged_" + "_".join(found), warnings


def resolve_output_paths(output_dir, base_name, fmt, exists=None):
    """Return the main output path, adding (1), (2), ... if it already exists."""
    if fmt not in VALID_FORMATS:
        raise ValueError(f"unsupported format: {fmt}")
    if exists is None:
        exists = os.path.exists

    ext = "." + fmt
    index = 0
    while True:
        suffix = "" if index == 0 else f"({index})"
        main_path = os.path.join(output_dir, f"{base_name}{suffix}{ext}")
        if not exists(main_path):
            return main_path
        index += 1


class App:
    def __init__(self, root):
        self.root = root
        root.title(WINDOW_TITLE)
        root.geometry("720x600")
        apply_window_icon(root)

        cfg = load_config()
        self.pdf_paths = []
        self.busy = False

        top = tk.Frame(root, padx=10, pady=8)
        top.pack(fill=tk.X)
        tk.Label(top, text="1) เลือกไฟล์ PDF หรือโฟลเดอร์:").pack(anchor="w")
        btns = tk.Frame(top)
        btns.pack(fill=tk.X, pady=(4, 0))
        tk.Button(btns, text="เลือกไฟล์...", command=self.pick_files, width=16).pack(side=tk.LEFT)
        tk.Button(btns, text="เลือกโฟลเดอร์...", command=self.pick_folder, width=18).pack(side=tk.LEFT, padx=6)
        tk.Button(btns, text="ล้างรายการ", command=self.clear_files).pack(side=tk.LEFT)

        self.listbox = tk.Listbox(root, height=7)
        self.listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=(6, 6))

        mid = tk.Frame(root, padx=10)
        mid.pack(fill=tk.X)
        tk.Label(mid, text="2) โฟลเดอร์ปลายทาง:").pack(anchor="w")
        outrow = tk.Frame(mid)
        outrow.pack(fill=tk.X, pady=(4, 0))
        # The destination folder always starts empty: the user must pick it via "..." before generating.
        self.out_dir_var = tk.StringVar(value="")
        self.out_dir_entry = tk.Entry(outrow, textvariable=self.out_dir_var, state="readonly")
        self.out_dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Button(outrow, text="...", command=self.pick_output_dir, width=3).pack(side=tk.LEFT, padx=4)

        fmtrow = tk.Frame(mid)
        fmtrow.pack(anchor="w", pady=(6, 0))
        tk.Label(fmtrow, text="รูปแบบผลลัพธ์:").pack(side=tk.LEFT)
        self.format_var = tk.StringVar(value=config_format(cfg))
        # ttk radiobuttons render clearly unselected when the variable is "" (classic tk shows
        # a filled dot on both on Windows for an empty variable).
        self.csv_radio = ttk.Radiobutton(fmtrow, text="CSV (.csv)", variable=self.format_var, value="csv")
        self.csv_radio.pack(side=tk.LEFT, padx=(6, 0))
        self.xlsx_radio = ttk.Radiobutton(fmtrow, text="Excel (.xlsx)", variable=self.format_var, value="xlsx")
        self.xlsx_radio.pack(side=tk.LEFT, padx=(6, 0))
        self.diag_var = tk.BooleanVar(value=False)
        tk.Checkbutton(fmtrow, text="โหมดวินิจฉัย (dry-run — ไม่เขียนไฟล์)", variable=self.diag_var).pack(
            side=tk.LEFT, padx=(18, 0)
        )

        runrow = tk.Frame(root, padx=10, pady=6)
        runrow.pack(fill=tk.X)
        self.go_btn = tk.Button(runrow, text="สร้างไฟล์", command=self.generate, bg="#d9ead3", font=("", 11, "bold"))
        self.go_btn.pack(side=tk.LEFT)
        self.status = tk.Label(runrow, text="", fg="#333")
        self.status.pack(side=tk.LEFT, padx=10)
        self.progress = ttk.Progressbar(runrow, length=240, mode="determinate")
        self.progress.pack(side=tk.RIGHT)

        tk.Label(root, text="รายงาน:").pack(anchor="w", padx=10)
        self.log = tk.Text(root, height=10, wrap="none")
        self.log.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))
        self.open_btn = tk.Button(root, text="เปิดโฟลเดอร์ผลลัพธ์", command=self.open_output_dir)
        self.open_btn.pack(pady=(0, 8))

        self._refresh_list()

    # ---- helpers ----
    def _refresh_list(self):
        self.listbox.delete(0, tk.END)
        for path in self.pdf_paths:
            self.listbox.insert(tk.END, os.path.basename(path))
        status = getattr(self, "status", None)
        if status is not None:
            status.config(text=f"{len(self.pdf_paths)} ไฟล์")

    def set_files(self, paths):
        seen = []
        for p in paths:
            if p not in seen:
                seen.append(p)
        self.pdf_paths = seen
        self._refresh_list()

    def pick_files(self):
        files = filedialog.askopenfilenames(
            title="เลือกไฟล์ PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        )
        if files:
            self.set_files(self.pdf_paths + list(files))

    def pick_folder(self):
        folder = filedialog.askdirectory(title="เลือกโฟลเดอร์ที่มี TRB*.pdf")
        if folder:
            self.set_files(self.pdf_paths + scan_pdf_files(folder))

    def clear_files(self):
        self.pdf_paths = []
        self._refresh_list()

    def pick_output_dir(self):
        current = self.out_dir_var.get().strip()
        kwargs = {"title": "เลือกโฟลเดอร์ปลายทาง"}
        initial = ""
        if current and os.path.isdir(current):
            initial = current
        else:
            saved = load_config().get("output_dir")
            if isinstance(saved, str) and saved.strip() and os.path.isdir(saved.strip()):
                initial = saved.strip()
            else:
                downloads = get_downloads_dir()
                if downloads and os.path.isdir(downloads):
                    initial = downloads
        if initial:
            kwargs["initialdir"] = initial
        folder = filedialog.askdirectory(**kwargs)
        if folder:
            if folder != current:
                self._last_output = None
            self.out_dir_var.set(folder)

    def generate(self):
        if self.busy:
            return
        if not self.pdf_paths:
            messagebox.showwarning("ยังไม่มีไฟล์", "กรุณาเลือกไฟล์ PDF ก่อน")
            return
        diag_mode = bool(self.diag_var.get())
        out_dir = self.out_dir_var.get().strip()
        fmt = self.format_var.get()
        if not diag_mode:
            if not out_dir:
                messagebox.showwarning(
                    "ยังไม่ได้เลือกโฟลเดอร์ปลายทาง",
                    "กรุณากดปุ่ม ... เพื่อเลือกโฟลเดอร์ปลายทางก่อน",
                )
                return
            if not os.path.isdir(out_dir):
                messagebox.showwarning("ไม่พบโฟลเดอร์", f"ไม่พบโฟลเดอร์ปลายทาง:\n{out_dir}")
                return
            if fmt not in VALID_FORMATS:
                messagebox.showwarning("ยังไม่ได้เลือกรูปแบบ", "กรุณาเลือก CSV หรือ XLSX ก่อน")
                return

        self.busy = True
        self.go_btn.config(state=tk.DISABLED)
        self.progress.config(value=0, maximum=len(self.pdf_paths))
        self.log.delete("1.0", tk.END)
        self.status.config(text="กำลังวินิจฉัย..." if diag_mode else "กำลังประมวลผล...")

        if not diag_mode:
            cfg = load_config()
            cfg.update({"output_dir": out_dir, "format": fmt})
            cfg.pop("long", None)

            def warn_config_save(detail):
                warning = f"บันทึก config ไม่สำเร็จ (การตั้งค่าจะไม่ถูกจำ):\n{detail}"
                self.log.insert(tk.END, f"  WARN บันทึก config ไม่สำเร็จ: {detail}\n")
                messagebox.showwarning("บันทึก config ไม่สำเร็จ", warning)

            save_config(cfg, on_error=warn_config_save)

        paths = list(self.pdf_paths)
        # Collect dead Tk wrapper cycles on the UI thread before starting the
        # worker: a GC pass inside the new thread can run tkinter __del__ and
        # deadlock against Thread.start() waiting on the main thread.
        gc.collect()
        if diag_mode:
            threading.Thread(target=self._run_diagnostics, args=(paths,), daemon=True).start()
        else:
            threading.Thread(target=self._run, args=(paths, out_dir, fmt), daemon=True).start()

    def _run_diagnostics(self, paths):
        def progress(done, _total, failed=False):  # noqa: ARG001 - diagnose_many passes failed= by keyword
            self.root.after(0, lambda: self.progress.config(value=done))

        try:
            report = diagnose_many(paths, progress=progress)
        except Exception as exc:
            self.root.after(0, self._done_with_error, str(exc))
            return
        lines = ["โหมดวินิจฉัย (dry-run) — ไม่เขียนไฟล์"]
        lines.extend(f"  {line}" for line in format_diagnostic_report(report))
        lines.extend(f"  WARN {warning}" for warning in report["warnings"])
        lines.extend(f"  ERR {name}: {msg}" for name, msg in report["errors"])
        self.root.after(0, lambda: self._done_diagnostic(lines))

    def _run(self, paths, out_dir, fmt):
        def progress(done, _total, failed=False):  # noqa: ARG001 - parse_many passes failed= by keyword
            self.root.after(0, lambda: self.progress.config(value=done))

        # Worker thread: report any failure in the GUI instead of crashing the thread.
        try:
            trb_map = {path: _extract_trb_or_none(path) for path in paths}
            base_name, naming_warnings = build_base_name(paths, trb_map)
            main_path = resolve_output_paths(out_dir, base_name, fmt)

            fileset, report = parse_many(paths, progress=progress)
            if report["files_ok"] == 0:
                details = "\n".join(f"ERR {name}: {msg}" for name, msg in report["errors"])
                raise RuntimeError(details or "ไม่มีไฟล์ที่อ่านได้")
            merged = merge(fileset)
            headers, rows = build_matrix(merged)
            n_serials = sum(len(v) for v in merged.values())

            if fmt == "csv":
                write_csv(headers, rows, main_path)
            else:
                write_xlsx(merged, main_path)
        except Exception as exc:
            msg = str(exc)
            self.root.after(0, self._done_with_error, msg)
            return

        lines = [
            "เสร็จสิ้น",
            "  ไฟล์อ่านสำเร็จ: {}  ไฟล์ล้มเหลว: {}".format(report["files_ok"], report["files_failed"]),
            f"  รวมสินค้า (SKU): {len(headers)}   รวม serial: {n_serials}",
            f"  ไฟล์ผลลัพธ์: {main_path}",
        ]
        lines.extend(f"  WARN {warning}" for warning in [*naming_warnings, *report["warnings"]])
        lines.extend(f"  ERR {name}: {msg}" for name, msg in report["errors"])
        self.root.after(0, lambda: self._done(True, main_path, lines))

    def _done_with_error(self, msg):
        self.busy = False
        self.go_btn.config(state=tk.NORMAL)
        self.progress.config(value=0)
        self.status.config(text="เกิดข้อผิดพลาด", fg="red")
        self.log.insert(tk.END, msg + "\n")

    def _done_diagnostic(self, lines):
        self.busy = False
        self.go_btn.config(state=tk.NORMAL)
        self.progress.config(value=0)
        self.status.config(text="วินิจฉัยเสร็จสิ้น", fg="green")
        self.log.insert(tk.END, "\n".join(lines) + "\n")

    def _done(self, _ok, out, lines):
        self.busy = False
        self.go_btn.config(state=tk.NORMAL)
        self.progress.config(value=0)
        self.status.config(text="สำเร็จ", fg="green")
        self._last_output = out
        self.log.insert(tk.END, "\n".join(lines) + "\n")

    def open_output_dir(self):
        folder = self._output_folder()
        if not os.path.isdir(folder):
            messagebox.showwarning("ไม่พบโฟลเดอร์", f"ไม่พบโฟลเดอร์นี้:\n{folder}")
            return
        try:
            os.startfile(folder)  # Windows only
        except Exception as exc:
            # Show the OS error instead of swallowing it.
            messagebox.showwarning("เปิดโฟลเดอร์ไม่ได้", f"{folder}\n{exc}")

    def _output_folder(self):
        """Folder to open: the last written output, else the chosen folder, else Downloads."""
        last = getattr(self, "_last_output", None)
        if last:
            return os.path.dirname(os.path.abspath(last))
        folder = self.out_dir_var.get().strip()
        if not folder:
            folder = get_downloads_dir()
        return folder


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
