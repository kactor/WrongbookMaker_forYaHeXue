import os
import sys

def resource_path(*parts: str) -> str:
    """
    用法：resource_path("assets", "font.otf")
    兼容开发态 & PyInstaller
    """
    # PyInstaller onefile 解包目录
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, *parts)

    # 开发态：从当前文件位置向上找项目根（包含 assets 的那层）
    here = os.path.abspath(os.path.dirname(__file__))  # .../src/wrongbook
    project_root = os.path.abspath(os.path.join(here, "..", ".."))  # .../（项目根）
    return os.path.join(project_root, *parts)
