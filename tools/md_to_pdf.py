#!/usr/bin/env python3
"""Markdown → PDF (한국어) 변환기.

심사용 설명서를 저장소 안에서 재생성할 수 있도록 외부 도구 없이 reportlab만 쓴다.
지원 문법: #, ##, ###, 문단, **굵게**, `코드`, - 목록, 1. 목록, | 표 |, ``` 코드블록, <!-- PAGEBREAK -->

    python tools/md_to_pdf.py 설명서.md 설명서.pdf "머리글"
"""

from __future__ import annotations

import re
import sys
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)

FONT_DIR = Path("/usr/share/fonts/pickle-hwp")
REGULAR = FONT_DIR / "NotoSansCJKkr-Regular.ttf"
BOLD = FONT_DIR / "NotoSansCJKkr-Bold.ttf"
MONO = FONT_DIR / "NotoSansMonoCJKkr-Regular.ttf"

NAVY = colors.HexColor("#1d3557")
GREY = colors.HexColor("#5d6d7e")
LIGHT = colors.HexColor("#eef2f7")


def register_fonts() -> None:
    pdfmetrics.registerFont(TTFont("KR", str(REGULAR)))
    pdfmetrics.registerFont(TTFont("KR-Bold", str(BOLD if BOLD.exists() else REGULAR)))
    pdfmetrics.registerFont(TTFont("KR-Mono", str(MONO if MONO.exists() else REGULAR)))
    pdfmetrics.registerFontFamily("KR", normal="KR", bold="KR-Bold", italic="KR", boldItalic="KR-Bold")


def styles() -> dict[str, ParagraphStyle]:
    return {
        "h1": ParagraphStyle("h1", fontName="KR-Bold", fontSize=19, leading=26, textColor=NAVY, spaceAfter=6, spaceBefore=0),
        "h2": ParagraphStyle("h2", fontName="KR-Bold", fontSize=12.5, leading=18, textColor=NAVY, spaceBefore=9, spaceAfter=3),
        "h3": ParagraphStyle("h3", fontName="KR-Bold", fontSize=10, leading=14, textColor=GREY, spaceBefore=6, spaceAfter=2),
        "body": ParagraphStyle("body", fontName="KR", fontSize=9.7, leading=15.2, alignment=TA_LEFT, spaceAfter=3.5, wordWrap="CJK"),
        "bullet": ParagraphStyle("bullet", fontName="KR", fontSize=9.7, leading=14.6, leftIndent=9, bulletIndent=1, spaceAfter=1.5, wordWrap="CJK"),
        "cell": ParagraphStyle("cell", fontName="KR", fontSize=8.5, leading=12.0, wordWrap="CJK"),
        "cellh": ParagraphStyle("cellh", fontName="KR-Bold", fontSize=8.5, leading=12.0, textColor=colors.white, wordWrap="CJK"),
        "code": ParagraphStyle("code", fontName="KR-Mono", fontSize=7.6, leading=10.6, textColor=colors.HexColor("#20313f")),
    }


def inline(text: str) -> str:
    out = escape(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`(.+?)`", r"<font name='KR-Mono' color='#b03a2e'>\1</font>", out)
    return out


def parse_table(lines: list[str], st: dict[str, ParagraphStyle], width: float, widths: list[float] | None = None) -> Table:
    rows = [ln.strip().strip("|").split("|") for ln in lines]
    rows = [[c.strip() for c in row] for row in rows]
    header, body = rows[0], [r for r in rows[1:] if not set("".join(r)) <= set("-: ")]
    ncols = max(len(header), max((len(r) for r in body), default=0))
    header += [""] * (ncols - len(header))
    body = [r + [""] * (ncols - len(r)) for r in body]
    data = [[Paragraph(inline(c), st["cellh"]) for c in header]]
    data += [[Paragraph(inline(c), st["cell"]) for c in row] for row in body]
    if widths and len(widths) == ncols:
        total = sum(widths)
        col_widths = [width * w / total for w in widths]
    else:
        col_widths = [width / ncols] * ncols
    table = Table(data, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#b9c6d4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
                ("TOPPADDING", (0, 0), (-1, -1), 2.6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ]
        )
    )
    return table


def build(md_text: str, out_path: Path, footer: str, width: float = A4[0] - 36 * mm) -> int:
    st = styles()
    flow: list = []
    lines = md_text.splitlines()
    pending_widths: list[float] | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped == "<!-- PAGEBREAK -->":
            flow.append(PageBreak())
            i += 1
            continue
        if not stripped:
            i += 1
            continue
        if stripped.startswith("```"):
            block = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            frame = Table([[Preformatted("\n".join(block), st["code"])]], colWidths=[width])
            frame.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f6f8")),
                        ("BOX", (0, 0), (-1, -1), 0.3, colors.HexColor("#c9d4de")),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            flow.append(frame)
            flow.append(Spacer(1, 4))
            continue
        if stripped.startswith("<!-- widths:"):
            hint = stripped[len("<!-- widths:"):].rstrip("-> ").split(",")
            pending_widths = [float(h) for h in hint if h.strip()]
            i += 1
            continue
        if stripped.startswith("|") and i + 1 < len(lines) and set(lines[i + 1].strip()) <= set("|-: "):
            table_lines = [stripped]
            i += 1
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            flow.append(parse_table(table_lines, st, width, pending_widths))
            pending_widths = None
            flow.append(Spacer(1, 5))
            continue
        if stripped.startswith("# "):
            flow.append(Paragraph(inline(stripped[2:]), st["h1"]))
            i += 1
            continue
        if stripped.startswith("## "):
            flow.append(Paragraph(inline(stripped[3:]), st["h2"]))
            i += 1
            continue
        if stripped.startswith("### "):
            flow.append(Paragraph(inline(stripped[4:]), st["h3"]))
            i += 1
            continue
        if stripped.startswith("> "):
            flow.append(Paragraph(inline(stripped[2:]), st["body"]))
            i += 1
            continue
        m = re.match(r"^([-*])\s+(.*)$", stripped)
        if m:
            flow.append(Paragraph(inline(m.group(2)), st["bullet"], bulletText="·"))
            i += 1
            continue
        m = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if m:
            flow.append(Paragraph(inline(m.group(2)), st["bullet"], bulletText=f"{m.group(1)}."))
            i += 1
            continue
        flow.append(Paragraph(inline(stripped), st["body"]))
        i += 1

    doc = BaseDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=15 * mm,
        bottomMargin=13 * mm,
        title=footer,
        author="최민서",
    )
    frame = Frame(
        doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )

    def on_page(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("KR", 7)
        canvas.setFillColor(GREY)
        canvas.drawString(doc.leftMargin, 8 * mm, footer)
        canvas.drawRightString(A4[0] - doc.rightMargin, 8 * mm, f"{doc_obj.page}")
        canvas.setStrokeColor(colors.HexColor("#c9d4de"))
        canvas.line(doc.leftMargin, 11 * mm, A4[0] - doc.rightMargin, 11 * mm)
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(id="all", frames=[frame], onPage=on_page)])
    doc.build(flow)
    return doc.page


def main() -> int:
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    footer = sys.argv[3] if len(sys.argv) > 3 else "문지기 · 최민서"
    register_fonts()
    pages = build(src.read_text(encoding="utf-8"), dst, footer)
    print(f"{dst} — {pages} pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
