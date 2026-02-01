import re
from typing import Dict, Tuple

def parse_lecture_map_text(text: str) -> Dict[int, Tuple[int, int]]:
    m: Dict[int, Tuple[int, int]] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        # 格式1：7,8,0
        if "," in line:
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3 and parts[0].isdigit():
                ln = int(parts[0])
                test_start = int(parts[1])
                hw_start = int(parts[2])
                m[ln] = (test_start, hw_start)
                continue

        # 格式2：第7讲 测试=8 作业=0
        mm = re.search(r"第(\d+)讲", line)
        if mm:
            ln = int(mm.group(1))
            t = re.search(r"测试\s*=\s*(-?\d+)", line)
            h = re.search(r"(作业|练习)\s*=\s*(-?\d+)", line)
            test_start = int(t.group(1)) if t else 0
            hw_start = int(h.group(2)) if h else 0
            m[ln] = (test_start, hw_start)
            continue

        raise ValueError(f"lecture_map.txt 存在无法解析的行：{raw}")

    if not m:
        raise ValueError("lecture_map.txt 为空或只有注释，未解析到任何讲次配置。")
    return m

def parse_lecture_map_file(path: str) -> Dict[int, Tuple[int, int]]:
    with open(path, "r", encoding="utf-8") as f:
        return parse_lecture_map_text(f.read())
