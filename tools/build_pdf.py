#!/usr/bin/env python3
"""제출용 PDF 빌드 — 본문 10쪽 + 부록 A~D.

    python tools/build_pdf.py --commit ab8b501 --video "https://youtu.be/..."
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT_DIR = ROOT.parents[1] / "documents" / "startup-prep" / "langchain-hackathon-2026"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", default="ab8b501")
    ap.add_argument("--video", default="제출 ZIP 내 `문지기_데모.mp4` (1분 43초)")
    ap.add_argument("--out", default=str(OUT_DIR / "langchain-hackathon_최민서_설명서_v1.pdf"))
    args = ap.parse_args()

    body = (DOCS / "설명서_본문.md").read_text(encoding="utf-8")
    appendix = (DOCS / "설명서_부록.md").read_text(encoding="utf-8")
    full = body + "\n\n<!-- PAGEBREAK -->\n\n" + appendix
    full = full.replace("{{COMMIT}}", args.commit).replace("{{VIDEO}}", args.video)

    tmp = DOCS / "_build.md"
    tmp.write_text(full, encoding="utf-8")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "md_to_pdf.py"),
            str(tmp),
            str(out),
            "문지기 · 최민서 · LangChain Personal Agent Hackathon 2026",
        ],
        check=True,
    )
    tmp.unlink()
    shutil.copy(out, DOCS / Path(out).name)
    print(f"제출본: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
