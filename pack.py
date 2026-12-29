"""打包跨语言验证归档，排除编译产物；供独立解压复跑。"""
from __future__ import annotations

import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE.parent / "evidence-mvp-crosslang.zip"
EXCLUDE_DIRS = {"bin", "obj", "target", "__pycache__"}
EXCLUDE_SUFFIXES = {".exe", ".class", ".pyc", ".log"}
EXCLUDE_NAMES = {"FEEDBACK-CROSSLANG.md"}  # 个人草稿含自查提示，不进入公开归档


def main() -> None:
    files = []
    for p in sorted(BASE.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(BASE)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if p.suffix in EXCLUDE_SUFFIXES or p.name in EXCLUDE_NAMES:
            continue
        files.append(p)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, Path("evidence-mvp-crosslang") / p.relative_to(BASE))
    print(f"zip: {OUT} ({OUT.stat().st_size} bytes, {len(files)} files)")


if __name__ == "__main__":
    main()
