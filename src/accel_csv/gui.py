"""tkinter GUI: pick PDFs -> generate a SKU x Serial CSV or XLSX."""

from __future__ import annotations

import contextlib
import json
import os
import threading
import tkinter as tk
from collections.abc import Callable
from tkinter import filedialog, messagebox, ttk

from platformdirs import user_config_dir

from .model import (
    build_matrix,
    extract_trb,
    get_downloads_dir,
    merge,
    parse_many,
    write_csv,
    write_long_csv,
    write_xlsx,
)

# appauthor=False avoids a duplicated app name on Windows; roaming=True maps to %APPDATA%.
CONFIG_PATH = os.path.join(user_config_dir("accel-csv", appauthor=False, roaming=True), "gui_config.json")
LEGACY_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gui_config.json")


VALID_FORMATS = ("csv", "xlsx")


def load_config():
    path = CONFIG_PATH
    if (
        not os.path.exists(path)
        and os.path.abspath(path) != os.path.abspath(LEGACY_CONFIG_PATH)
        and os.path.exists(LEGACY_CONFIG_PATH)
    ):
        path = LEGACY_CONFIG_PATH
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


def config_output_dir(cfg):
    """Return saved output folder, falling back to Downloads."""
    value = cfg.get("output_dir")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return get_downloads_dir()


def config_format(cfg):
    """Return saved output format, or '' when unset/invalid (old keys ignored)."""
    value = cfg.get("format")
    return value if value in VALID_FORMATS else ""


def config_long(cfg):
    """Return saved long-list flag as 0 or 1."""
    try:
        return 1 if int(cfg.get("long", 0)) else 0
    except (TypeError, ValueError):
        return 0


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


def resolve_output_paths(output_dir, base_name, fmt, with_long=False, exists=None):
    """Return (main_path, long_path).

    Adds (1), (2), ... before the extension until the target file(s) are free.
    long_path is set only for CSV with long list; XLSX keeps Long as a sheet.
    """
    if fmt not in VALID_FORMATS:
        raise ValueError(f"unsupported format: {fmt}")
    if exists is None:
        exists = os.path.exists

    ext = "." + fmt
    index = 0
    while True:
        suffix = "" if index == 0 else f"({index})"
        main_path = os.path.join(output_dir, f"{base_name}{suffix}{ext}")
        long_path = os.path.join(output_dir, f"{base_name}{suffix}_long.csv") if fmt == "csv" and with_long else None
        if not exists(main_path) and (long_path is None or not exists(long_path)):
            return main_path, long_path
        index += 1


class App:
    def __init__(self, root):
        self.root = root
        root.title("PDF -> SKU x Serial CSV / XLSX")
        root.geometry("720x600")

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
        self.out_dir_var = tk.StringVar(value=config_output_dir(cfg))
        self.out_dir_entry = tk.Entry(outrow, textvariable=self.out_dir_var, state="readonly")
        self.out_dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Button(outrow, text="...", command=self.pick_output_dir, width=3).pack(side=tk.LEFT, padx=4)

        fmtrow = tk.Frame(mid)
        fmtrow.pack(anchor="w", pady=(6, 0))
        tk.Label(fmtrow, text="รูปแบบผลลัพธ์:").pack(side=tk.LEFT)
        self.format_var = tk.StringVar(value=config_format(cfg))
        tk.Radiobutton(fmtrow, text="CSV (.csv)", variable=self.format_var, value="csv").pack(side=tk.LEFT, padx=(6, 0))
        tk.Radiobutton(fmtrow, text="Excel (.xlsx)", variable=self.format_var, value="xlsx").pack(
            side=tk.LEFT, padx=(6, 0)
        )

        opts = tk.Frame(mid)
        opts.pack(anchor="w", pady=(6, 0))
        self.long_var = tk.IntVar(value=config_long(cfg))
        tk.Checkbutton(opts, text="สร้างลิสต์ยาว (SKU, SN) เพิ่ม", variable=self.long_var).pack(side=tk.LEFT)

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
        if current and os.path.isdir(current):
            kwargs["initialdir"] = current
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
        out_dir = self.out_dir_var.get().strip()
        if not out_dir or not os.path.isdir(out_dir):
            messagebox.showwarning("ไม่พบโฟลเดอร์", f"ไม่พบโฟลเดอร์ปลายทาง:\n{out_dir or '(ว่าง)'}")
            return
        fmt = self.format_var.get()
        if fmt not in VALID_FORMATS:
            messagebox.showwarning("ยังไม่ได้เลือกรูปแบบ", "กรุณาเลือก CSV หรือ XLSX ก่อน")
            return

        self.busy = True
        self.go_btn.config(state=tk.DISABLED)
        self.progress.config(value=0, maximum=len(self.pdf_paths))
        self.log.delete("1.0", tk.END)
        self.status.config(text="กำลังประมวลผล...")

        long_list = bool(self.long_var.get())
        cfg = load_config()
        cfg.update({"output_dir": out_dir, "format": fmt, "long": 1 if long_list else 0})

        def warn_config_save(detail):
            warning = f"บันทึก config ไม่สำเร็จ (การตั้งค่าจะไม่ถูกจำ):\n{detail}"
            self.log.insert(tk.END, f"  WARN บันทึก config ไม่สำเร็จ: {detail}\n")
            messagebox.showwarning("บันทึก config ไม่สำเร็จ", warning)

        save_config(cfg, on_error=warn_config_save)

        paths = list(self.pdf_paths)
        threading.Thread(target=self._run, args=(paths, out_dir, fmt, long_list), daemon=True).start()

    def _run(self, paths, out_dir, fmt, long_list):
        def progress(done, _total, failed=False):  # noqa: ARG001 - parse_many passes failed= by keyword
            self.root.after(0, lambda: self.progress.config(value=done))

        # Worker thread: report any failure in the GUI instead of crashing the thread.
        try:
            trb_map = {path: _extract_trb_or_none(path) for path in paths}
            base_name, naming_warnings = build_base_name(paths, trb_map)
            main_path, long_path = resolve_output_paths(out_dir, base_name, fmt, with_long=long_list)

            fileset, report = parse_many(paths, progress=progress)
            merged = merge(fileset)
            headers, rows = build_matrix(merged)
            n_serials = sum(len(v) for v in merged.values())

            extra = []
            if fmt == "csv":
                write_csv(headers, rows, main_path)
                if long_list:
                    write_long_csv(merged, long_path)
                    extra.append(long_path)
            else:
                write_xlsx(merged, main_path, with_long_sheet=long_list)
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
        lines.extend(f"  เพิ่มเติม: {extra_path}" for extra_path in extra)
        lines.extend(f"  WARN {warning}" for warning in [*naming_warnings, *report["warnings"]])
        lines.extend(f"  ERR {name}: {msg}" for name, msg in report["errors"])
        self.root.after(0, lambda: self._done(True, main_path, lines))

    def _done_with_error(self, msg):
        self.busy = False
        self.go_btn.config(state=tk.NORMAL)
        self.progress.config(value=0)
        self.status.config(text="เกิดข้อผิดพลาด", fg="red")
        self.log.insert(tk.END, msg + "\n")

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
