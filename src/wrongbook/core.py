import os
import re
import time
import zipfile
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional, Callable

import pandas as pd
import fitz  # PyMuPDF

from .lecture_map import parse_lecture_map_file
from .resources import resource_path


LogCB = Optional[Callable[[str], None]]
ProgressCB = Optional[Callable[[int, int, str], None]]  # done, total, name


@dataclass
class Student:
    name: str
    errors: Dict[int, Dict[str, List[int]]]  # ln -> {"测试":[...], "作业":[...]}


def _log(log_cb: LogCB, msg: str):
    if log_cb:
        log_cb(msg)


def parse_lecture_from_column(column_name: str) -> Tuple[Optional[int], Optional[str]]:
    m = re.search(r"第(\d+)讲(测试|作业)", str(column_name))
    if not m:
        return None, None
    return int(m.group(1)), m.group(2)


def parse_error_numbers(cell) -> List[int]:
    if pd.isna(cell):
        return []
    s = str(cell).strip()
    if not s:
        return []
    nums = re.findall(r"-?\d+", s)
    out = []
    for x in nums:
        try:
            v = int(x)
            if v != 0:
                out.append(v)
        except Exception:
            pass
    return out


def safe_filename(name: str) -> str:
    name = str(name).strip()
    return re.sub(r'[\\/:*?"<>|]+', "_", name) or "未命名"


def unique_preserve(seq):
    seen = set()
    out = []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def read_students(excel_path: str) -> Tuple[List[Student], List[int]]:
    df = pd.read_excel(excel_path, engine="openpyxl")
    cols = list(df.columns)

    # 姓名列
    if "学生姓名" in cols:
        name_col = "学生姓名"
    else:
        name_col = next((c for c in cols if "姓名" in str(c)), None)
        if name_col is None:
            raise ValueError("Excel 中未找到“学生姓名/姓名”列")

    col_idx = {c: i for i, c in enumerate(cols)}

    lecture_columns: Dict[int, Dict[str, int]] = {}
    for c in cols:
        ln, lt = parse_lecture_from_column(c)
        if ln is None:
            continue
        lecture_columns.setdefault(ln, {})[lt] = col_idx[c]

    lecture_order = sorted(lecture_columns.keys())
    name_i = col_idx[name_col]

    students: List[Student] = []
    for row in df.itertuples(index=False, name=None):
        raw_name = row[name_i]
        if pd.isna(raw_name):
            continue
        student_name = str(raw_name).strip()
        if not student_name:
            continue

        errors: Dict[int, Dict[str, List[int]]] = {}
        for ln in lecture_order:
            mapping = lecture_columns.get(ln, {})
            per: Dict[str, List[int]] = {}

            ti = mapping.get("测试")
            hi = mapping.get("作业")

            if ti is not None:
                arr = parse_error_numbers(row[ti])
                if arr:
                    per["测试"] = arr
            if hi is not None:
                arr = parse_error_numbers(row[hi])
                if arr:
                    per["作业"] = arr

            if per:
                errors[ln] = per

        students.append(Student(name=student_name, errors=errors))

    return students, lecture_order


def question_to_page_index(start_page_1based: int, question_no_1based: int) -> int:
    return start_page_1based + question_no_1based - 2  # 0-based


def plan_pages(student: Student, lecture_order: List[int], lecture_map: Dict[int, Tuple[int, int]], warn: List[str]) -> List[Tuple[str, int]]:
    pages: List[Tuple[str, int]] = []
    for ln in lecture_order:
        per = student.errors.get(ln)
        if not per:
            continue

        start = lecture_map.get(ln)
        if not start:
            warn.append(f"讲次 {ln} 未配置起始页，已跳过该讲。")
            continue

        test_start, hw_start = start

        if test_start > 0:
            for q in per.get("测试", []):
                if q > 0:
                    pages.append(("test", question_to_page_index(test_start, q)))
        else:
            if per.get("测试"):
                warn.append(f"第{ln}讲没有测试题库(start={test_start})，但Excel里有测试错题，已跳过。")

        if hw_start > 0:
            for q in per.get("作业", []):
                if q > 0:
                    pages.append(("hw", question_to_page_index(hw_start, q)))
        else:
            if per.get("作业"):
                warn.append(f"第{ln}讲没有作业题库(start={hw_start})，但Excel里有作业错题，已跳过。")

    return unique_preserve(pages)


def stamp_name_on_first_page(page: fitz.Page, name: str, fontfile: Optional[str], fontsize=20.05):
    rects = page.search_for("姓名：")
    if not rects:
        raise RuntimeError("封面PDF里没找到“姓名：”。请确认封面是可搜索文本（不是纯图片）。")

    rect = sorted(rects, key=lambda r: (r.y0, r.x0))[-1]
    x = rect.x1
    y = rect.y0 + rect.height * 0.85

    fontname = "helv"
    if fontfile:
        page.insert_font(fontname="CN", fontfile=fontfile)
        fontname = "CN"

    page.insert_text((x, y), name, fontname=fontname, fontsize=fontsize,color=(0.45, 0.45, 0.45),)


def build_wrongbook_zip(
    *,
    excel_path: str,
    test_pdf_path: str,
    hw_pdf_path: Optional[str],
    cover_pdf_path: str,
    lecture_map_path: str,
    out_dir: str,
    skip_empty: bool = True,
    fontfile: Optional[str] = None,
    log_cb: LogCB = None,
    progress_cb: ProgressCB = None,
) -> str:
    """
    生成：每个学生1个错题集PDF + report.txt + 打包成zip
    返回 zip 路径
    """
    t0 = time.perf_counter()
    os.makedirs(out_dir, exist_ok=True)

    if not fontfile:
        fontfile = resource_path("assets", "font.otf")

    warn: List[str] = []
    err: List[str] = []

    _log(log_cb, "读取 Excel…")
    students, lecture_order = read_students(excel_path)

    _log(log_cb, f"学生数={len(students)}；检测到讲次={lecture_order}")

    _log(log_cb, "读取讲次起始页 lecture_map.txt…")
    lecture_map = parse_lecture_map_file(lecture_map_path)

    _log(log_cb, "打开 PDF 资源…")
    cover_bytes = open(cover_pdf_path, "rb").read()
    test_doc = fitz.open(test_pdf_path)
    hw_doc = fitz.open(hw_pdf_path) if hw_pdf_path else None

    run_tag = time.strftime("%Y%m%d_%H%M%S")
    run_folder = os.path.join(out_dir, f"错题集输出_{run_tag}")
    os.makedirs(run_folder, exist_ok=True)

    ok, skipped, failed = 0, 0, 0
    total = len(students)

    for i, s in enumerate(students, start=1):
        if progress_cb:
            progress_cb(i - 1, total, s.name)

        try:
            pages = plan_pages(s, lecture_order, lecture_map, warn)
            if skip_empty and not pages:
                skipped += 1
                continue

            out = fitz.open()
            out.insert_pdf(fitz.open("pdf", cover_bytes))
            stamp_name_on_first_page(out[0], s.name, fontfile)

            for src, idx in pages:
                if src == "test":
                    if 0 <= idx < test_doc.page_count:
                        out.insert_pdf(test_doc, from_page=idx, to_page=idx)
                    else:
                        warn.append(f"[{s.name}] 测试页码越界 idx={idx}")
                else:
                    if hw_doc is None:
                        warn.append(f"[{s.name}] 存在作业错题但未提供作业题源PDF，已跳过作业页。")
                        continue
                    if 0 <= idx < hw_doc.page_count:
                        out.insert_pdf(hw_doc, from_page=idx, to_page=idx)
                    else:
                        warn.append(f"[{s.name}] 作业页码越界 idx={idx}")

            out_path = os.path.join(run_folder, f"{safe_filename(s.name)}_错题集.pdf")
            out.save(out_path, deflate=True, garbage=4)
            out.close()
            ok += 1

        except Exception as e:
            failed += 1
            err.append(f"[{s.name}] 处理失败：{e}")
        finally:
            if progress_cb:
                progress_cb(i, total, s.name)

    test_doc.close()
    if hw_doc:
        hw_doc.close()

    # 写 report
    report_path = os.path.join(run_folder, "report.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"成功={ok} 跳过={skipped} 失败={failed}\n\n")
        if warn:
            f.write("【Warnings】\n")
            f.write("\n".join(warn) + "\n\n")
        if err:
            f.write("【Errors】\n")
            f.write("\n".join(err) + "\n")

    # 打 zip
    zip_path = os.path.join(out_dir, f"错题集_{run_tag}.zip")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for fn in os.listdir(run_folder):
            full = os.path.join(run_folder, fn)
            z.write(full, arcname=fn)

    dt = time.perf_counter() - t0
    _log(log_cb, f"完成：成功={ok} 跳过={skipped} 失败={failed} 用时={dt:.2f}s")
    _log(log_cb, f"ZIP：{zip_path}")
    return zip_path
