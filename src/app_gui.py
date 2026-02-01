import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from wrongbook.core import build_wrongbook_zip
from wrongbook.resources import resource_path

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("错题集生成器")
        self.geometry("820x560")

        self.var_excel = tk.StringVar()
        self.var_test = tk.StringVar()
        self.var_hw = tk.StringVar()
        self.var_cover = tk.StringVar()
        self.var_lecture = tk.StringVar()
        self.var_outdir = tk.StringVar(value=os.getcwd())
        self.var_skip = tk.BooleanVar(value=True)
        self.var_font = tk.StringVar(value=resource_path("assets", "font.otf"))

        self.worker = None
        self._build()

    def _build(self):
        pad = {"padx": 10, "pady": 6}
        frm = ttk.Frame(self)
        frm.pack(fill="both", expand=True)

        lf = ttk.LabelFrame(frm, text="输入")
        lf.pack(fill="x", **pad)

        self._row_file(lf, "Excel（错题汇总）", self.var_excel, [("Excel", "*.xlsx;*.xls")])
        self._row_file(lf, "题源PDF（测试，可选）", self.var_test, [("PDF", "*.pdf")], allow_clear=True)
        self._row_file(lf, "题源PDF（作业，可选）", self.var_hw, [("PDF", "*.pdf")], allow_clear=True)
        self._row_file(lf, "封面PDF", self.var_cover, [("PDF", "*.pdf")])
        self._row_file(lf, "lecture_map.txt", self.var_lecture, [("Text", "*.txt")])

        lf2 = ttk.LabelFrame(frm, text="输出与选项")
        lf2.pack(fill="x", **pad)

        row = ttk.Frame(lf2); row.pack(fill="x", padx=10, pady=6)
        ttk.Label(row, text="输出目录", width=16).pack(side="left")
        ttk.Entry(row, textvariable=self.var_outdir).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(row, text="选择…", command=self.pick_outdir).pack(side="left")

        rowf = ttk.Frame(lf2); rowf.pack(fill="x", padx=10, pady=6)
        ttk.Label(rowf, text="字体文件", width=16).pack(side="left")
        ttk.Entry(rowf, textvariable=self.var_font).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(rowf, text="选择…", command=self.pick_font).pack(side="left")

        ttk.Checkbutton(lf2, text="跳过没有错题的学生", variable=self.var_skip).pack(anchor="w", padx=14, pady=4)

        act = ttk.Frame(frm); act.pack(fill="x", **pad)
        self.btn_run = ttk.Button(act, text="开始生成（zip）", command=self.on_run)
        self.btn_run.pack(side="left")
        self.pb = ttk.Progressbar(act, mode="determinate")
        self.pb.pack(side="right", fill="x", expand=True, padx=10)

        logf = ttk.LabelFrame(frm, text="日志")
        logf.pack(fill="both", expand=True, **pad)
        self.txt = tk.Text(logf, height=12)
        self.txt.pack(fill="both", expand=True, padx=10, pady=8)
        self.txt.configure(state="disabled")

    def _row_file(self, parent, label, var, filetypes, allow_clear=False):
        row = ttk.Frame(parent)
        row.pack(fill="x", padx=10, pady=4)
        ttk.Label(row, text=label, width=16).pack(side="left")
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(row, text="选择…", command=lambda: self.pick_file(var, filetypes)).pack(side="left")
        if allow_clear:
            ttk.Button(row, text="清空", command=lambda: var.set("")).pack(side="left", padx=6)

    def pick_file(self, var, filetypes):
        p = filedialog.askopenfilename(filetypes=filetypes)
        if p:
            var.set(p)

    def pick_outdir(self):
        p = filedialog.askdirectory()
        if p:
            self.var_outdir.set(p)

    def pick_font(self):
        p = filedialog.askopenfilename(filetypes=[("Font", "*.ttf;*.otf;*.ttc")])
        if p:
            self.var_font.set(p)

    def log(self, msg: str):
        self.txt.configure(state="normal")
        self.txt.insert("end", msg + "\n")
        self.txt.see("end")
        self.txt.configure(state="disabled")

    def validate(self):
        missing = []
        if not self.var_excel.get(): missing.append("Excel")
        if not self.var_test.get(): missing.append("测试题源PDF")
        if not self.var_cover.get(): missing.append("封面PDF")
        if not self.var_lecture.get(): missing.append("lecture_map.txt")
        if missing:
            messagebox.showerror("缺少必填项", "请先选择：\n- " + "\n- ".join(missing))
            return False
        if not os.path.isdir(self.var_outdir.get()):
            messagebox.showerror("输出目录无效", "输出目录不存在。")
            return False
        return True

    def on_run(self):
        if self.worker and self.worker.is_alive():
            return
        if not self.validate():
            return

        self.btn_run.configure(state="disabled")
        self.pb.configure(value=0, maximum=100)
        self.log("———开始———")

        def progress_cb(done, total, name):
            pct = int(done * 100 / total) if total else 0
            self.after(0, lambda: self.pb.configure(value=pct))
            self.after(0, lambda: self.title(f"错题集生成器  {done}/{total}  {name}"))

        def target():
            try:
                zip_path = build_wrongbook_zip(
                    excel_path=self.var_excel.get(),
                    test_pdf_path=self.var_test.get(),
                    hw_pdf_path=self.var_hw.get() or None,
                    cover_pdf_path=self.var_cover.get(),
                    lecture_map_path=self.var_lecture.get(),
                    out_dir=self.var_outdir.get(),
                    skip_empty=self.var_skip.get(),
                    fontfile=self.var_font.get() or None,
                    log_cb=lambda s: self.after(0, lambda: self.log(s)),
                    progress_cb=progress_cb,
                )
                self.after(0, lambda: messagebox.showinfo("完成", f"已生成：\n{zip_path}"))
            except Exception as e:
                self.after(0, lambda: self.log(f"[ERROR] {e}"))
                self.after(0, lambda: messagebox.showerror("失败", "生成失败，请查看日志。"))
            finally:
                self.after(0, lambda: self.btn_run.configure(state="normal"))

        self.worker = threading.Thread(target=target, daemon=True)
        self.worker.start()

if __name__ == "__main__":
    App().mainloop()
