"""tkinter GUI: pick PDFs -> generate a SKU x Serial CSV."""

import json
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .model import (
    build_matrix,
    default_output_path,
    get_downloads_dir,
    merge,
    parse_many,
    write_csv,
    write_long_csv,
    write_xlsx,
)

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gui_config.json")


def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return {}


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as handle:
            json.dump(cfg, handle, ensure_ascii=False, indent=2)
    except Exception:
        pass


def scan_pdf_files(path):
    """Return TRB*.pdf file paths under a folder, sorted."""
    return [
        os.path.join(path, name)
        for name in sorted(os.listdir(path))
        if name.lower().startswith("trb") and name.lower().endswith(".pdf")
    ]


class App:
    def __init__(self, root):
        self.root = root
        root.title("PDF -> SKU x Serial CSV")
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
        tk.Label(mid, text="2) ไฟล์ผลลัพธ์:").pack(anchor="w")
        outrow = tk.Frame(mid)
        outrow.pack(fill=tk.X, pady=(4, 0))
        default_out = cfg.get("output") or default_output_path(get_downloads_dir())
        self.out_var = tk.StringVar(value=default_out)
        self.out_var.trace_add("write", self._on_output_path_changed)
        tk.Entry(outrow, textvariable=self.out_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Button(outrow, text="...", command=self.pick_output, width=3).pack(side=tk.LEFT, padx=4)

        opts = tk.Frame(mid)
        opts.pack(anchor="w", pady=(6, 0))
        self.xlsx_var = tk.IntVar(value=cfg.get("xlsx", 0))
        self.long_var = tk.IntVar(value=cfg.get("long", 0))
        tk.Checkbutton(opts, text="บันทึกเป็น Excel (.xlsx) เพิ่ม", variable=self.xlsx_var).pack(side=tk.LEFT)
        tk.Checkbutton(opts, text="สร้างลิสต์ยาว (SKU, SN) เพิ่ม", variable=self.long_var).pack(side=tk.LEFT, padx=10)

        runrow = tk.Frame(root, padx=10, pady=6)
        runrow.pack(fill=tk.X)
        self.go_btn = tk.Button(runrow, text="สร้าง CSV", command=self.generate, bg="#d9ead3", font=("", 11, "bold"))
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
            status.config(text="{} ไฟล์".format(len(self.pdf_paths)))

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

    def pick_output(self):
        chosen = filedialog.asksaveasfilename(
            title="บันทึกเป็น",
            defaultextension=".csv",
            initialfile=os.path.basename(self.out_var.get()) or "accel.csv",
            filetypes=[("CSV", "*.csv"), ("Excel", "*.xlsx"), ("All files", "*.*")],
        )
        if chosen:
            self.out_var.set(chosen)

    def generate(self):
        if self.busy:
            return
        if not self.pdf_paths:
            messagebox.showwarning("ยังไม่มีไฟล์", "กรุณาเลือกไฟล์ PDF ก่อน")
            return
        out = self.out_var.get().strip()
        if not out:
            out = default_output_path(get_downloads_dir())
            self.out_var.set(out)
        if os.path.exists(out):
            if not messagebox.askyesno("ยืนยัน", "ไฟล์ผลลัพธ์มีอยู่แล้ว จะทับไฟล์เดิมหรือไม่?"):
                return

        self.busy = True
        self.go_btn.config(state=tk.DISABLED)
        self.progress.config(value=0, maximum=len(self.pdf_paths))
        self.log.delete("1.0", tk.END)
        self.status.config(text="กำลังประมวลผล...")

        cfg = load_config()
        cfg.update({"xlsx": self.xlsx_var.get(), "long": self.long_var.get(), "output": out})
        save_config(cfg)

        threading.Thread(target=self._run, args=(out,), daemon=True).start()

    def _run(self, out):
        def progress(done, _total, failed=False):
            self.root.after(0, lambda: self.progress.config(value=done))

        try:
            fileset, report = parse_many(self.pdf_paths, progress=progress)
            merged = merge(fileset)
            headers, rows = build_matrix(merged)
            n_serials = sum(len(v) for v in merged.values())
            write_csv(headers, rows, out)

            extra = []
            if self.long_var.get():
                long_path = out.rsplit(".", 1)[0] + "_long.csv"
                write_long_csv(merged, long_path)
                extra.append(long_path)
            if self.xlsx_var.get():
                xlsx_path = out.rsplit(".", 1)[0] + ".xlsx"
                write_xlsx(merged, xlsx_path, with_long_sheet=bool(self.long_var.get()))
                extra.append(xlsx_path)
        # Worker thread: report any failure in the GUI instead of crashing the thread.
        except Exception as exc:
            msg = str(exc)
            self.root.after(0, self._done_with_error, msg)
            return

        lines = [
            "เสร็จสิ้น",
            "  ไฟล์อ่านสำเร็จ: {}  ไฟล์ล้มเหลว: {}".format(report["files_ok"], report["files_failed"]),
            "  รวมสินค้า (SKU): {}   รวม serial: {}".format(len(headers), n_serials),
            "  ไฟล์ผลลัพธ์: {}".format(out),
        ]
        for extra_path in extra:
            lines.append("  เพิ่มเติม: {}".format(extra_path))
        for name, msg in report["errors"]:
            lines.append("  ERR {}: {}".format(name, msg))
        self.root.after(0, lambda: self._done(True, out, lines))

    def _done_with_error(self, msg):
        self.busy = False
        self.go_btn.config(state=tk.NORMAL)
        self.progress.config(value=0)
        self.status.config(text="เกิดข้อผิดพลาด", fg="red")
        self.log.insert(tk.END, msg + "\n")

    def _done(self, ok, out, lines):
        self.busy = False
        self.go_btn.config(state=tk.NORMAL)
        self.progress.config(value=0)
        self.status.config(text="สำเร็จ", fg="green")
        self._last_output = out
        self.log.insert(tk.END, "\n".join(lines) + "\n")

    def open_output_dir(self):
        folder = self._output_folder()
        if not os.path.isdir(folder):
            messagebox.showwarning("ไม่พบโฟลเดอร์", "ไม่พบโฟลเดอร์นี้:\n{}".format(folder))
            return
        try:
            os.startfile(folder)  # Windows only
        except Exception as exc:
            # Show the OS error instead of swallowing it.
            messagebox.showwarning("เปิดโฟลเดอร์ไม่ได้", "{}\n{}".format(folder, exc))

    def _output_folder(self):
        """Folder to open: the last written output, else the path box, else Downloads."""
        path = getattr(self, "_last_output", None) or self.out_var.get().strip()
        if not path:
            path = default_output_path(get_downloads_dir())
        return os.path.dirname(os.path.abspath(path))

    def _on_output_path_changed(self, *_args):
        """Forget the last output once the path box points somewhere else."""
        last = getattr(self, "_last_output", None)
        if not last:
            return
        current = self.out_var.get().strip()
        if not current or os.path.normcase(os.path.abspath(current)) != os.path.normcase(os.path.abspath(last)):
            self._last_output = None


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
