#!/usr/bin/env python3
"""데모 영상 생성기 — 실제 실행 기록을 화면으로 재생한다.

실제 화면 녹화 대신, `runs/2026-12-18_main`의 산출물을 그대로 읽어 터미널 화면처럼 그린다.
각 장면의 길이는 나레이션(mp3) 길이에 맞춘다.

    python tools/make_video.py --out docs/문지기_데모.mp4
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
W, H = 1280, 720
BG = (13, 17, 23)
BAR = (22, 28, 37)
FG = (201, 209, 217)
DIM = (110, 122, 138)
GREEN = (63, 185, 80)
YELLOW = (210, 153, 34)
RED = (248, 81, 73)
BLUE = (88, 166, 255)
CYAN = (86, 182, 194)


@dataclass
class Scene:
    key: str
    title: str
    caption: str
    narration: str
    states: list[list[tuple[str, str]]] = field(default_factory=list)  # (색, 줄)
    audio: Path | None = None
    figure: str = ""  # 화면 가운데 큰 숫자·키워드


def anim(states: list[list[tuple[str, str]]], *, long_hold: int = 0) -> list[list[tuple[str, str]]]:
    """마지막 상태를 몇 번 더 반복해 화면이 멈춰 보이게 한다."""
    return states + [states[-1]] * long_hold


def load_run() -> dict:
    return json.loads((ROOT / "runs/2026-12-18_main/trace.json").read_text(encoding="utf-8"))


def build_scenes() -> list[Scene]:
    trace = load_run()
    events = {r["event_id"]: r for r in trace["events"]}

    s1 = Scene(
        "s1",
        "문제 — 공고는 매일 쏟아진다",
        "공고 13~20건/일 · 실제로 쓸 수 있는 건 1~2건 · 하루 30~60분 소모",
        "지원 공고는 하루에 열세 건에서 스무 건까지 들어옵니다. 그중 실제로 지원할 수 있는 건 한두 건. "
        "나머지를 가려내는 데 매일 삼십 분에서 육십 분이 사라집니다. 지원자 최민서 님의 실제 상황입니다.",
    )
    s1.states = anim(
        [
            [("dim", "")],
            [("dim", "~/gatekeeper")],
            [("fg", "$ ls data/notices")],
            [("fg", "$ ls data/notices"), ("dim", "N01.json  N02.json  N03.json  N04.json  N05.json  N06.json")],
            [
                ("fg", "$ ls data/notices"),
                ("dim", "N01.json  N02.json  N03.json  N04.json  N05.json  N06.json"),
                ("dim", "N07.json  N08.json  N09.json  N10.json  N11.json  N12.json  N13.json"),
                ("dim", "N14.json  N15.json  N16.json  N17.json      ← 공고 17건"),
            ],
            [
                ("fg", "$ ls data/notices"),
                ("dim", "N01.json  N02.json  N03.json  N04.json  N05.json  N06.json"),
                ("dim", "N07.json  N08.json  N09.json  N10.json  N11.json  N12.json  N13.json"),
                ("dim", "N14.json  N15.json  N16.json  N17.json      ← 공고 17건"),
                ("red", ""),
                ("red", "  원문 열고 자격 대조 · 이미 본 건지 확인 · 남은 날에 서류가 만들어지는지 계산"),
                ("red", "  → 하루 30~60분. 이 시간에 지원서를 쓰지 못한다."),
            ],
        ],
        long_hold=3,
    )

    s2 = Scene(
        "s2",
        "정상 작동 — 판정 → 카드 → 초안",
        "E08 · 서울시 제12회 임기제 · ACT · 도구 7회 · 11.5초",
        "문지기는 먼저 판문 여섯 개를 돌립니다. 중복, 상태, 마감, 자격, 여유, 정합. "
        "판정은 코드가 하고, 인공지능은 그 판정을 설명하고 서류를 씁니다. "
        "서울시 제12회 임기제 공고. 마감까지 열흘, 서류 아홉 종이면 칠 일이 필요합니다. 통과. "
        "판단카드와 체크리스트, 지원초안까지 십여 초 안에 나옵니다.",
    )
    s2.states = anim(
        [
            [("dim", "$ python run.py --only E08")],
            [
                ("dim", "$ python run.py --only E08"),
                ("cyan", "  run_gate(N07)  →  ACT · D-10 · 준비 7일 · 사용 가능 9일"),
            ],
            [
                ("dim", "$ python run.py --only E08"),
                ("cyan", "  run_gate(N07)  →  ACT · D-10 · 준비 7일 · 사용 가능 9일"),
                ("fg", "  load_notice(N07) → 응시원서·이력서·자기소개서·직무수행계획서 …9종"),
                ("fg", "  get_profile()    → 만 38세 · 미취업자 · goal=employment"),
            ],
            [
                ("dim", "$ python run.py --only E08"),
                ("cyan", "  run_gate(N07)  →  ACT · D-10 · 준비 7일 · 사용 가능 9일"),
                ("fg", "  load_notice(N07) → 응시원서·이력서·자기소개서·직무수행계획서 …9종"),
                ("fg", "  get_profile()    → 만 38세 · 미취업자 · goal=employment"),
                ("green", "  write_decision(N07, ACT)          → 원장 기록"),
                ("green", "  write_card(N07, 판단카드/체크리스트/지원초안) → cards/ 3개"),
            ],
            [
                ("dim", "$ python run.py --only E08"),
                ("cyan", "  run_gate(N07)  →  ACT · D-10 · 준비 7일 · 사용 가능 9일"),
                ("fg", "  load_notice(N07) → 응시원서·이력서·자기소개서·직무수행계획서 …9종"),
                ("fg", "  get_profile()    → 만 38세 · 미취업자 · goal=employment"),
                ("green", "  write_decision(N07, ACT)          → 원장 기록"),
                ("green", "  write_card(N07, 판단카드/체크리스트/지원초안) → cards/ 3개"),
                ("dim", ""),
                ("yellow", "  [판단카드]  G1~G6 통과 · 원문 확인 필요 2건"),
                ("fg", "  · 오늘: 주민등록초본·졸업증명서·경력증명서 발급 신청"),
                ("fg", "  · D-3: 자기소개서·직무수행계획서 초안 완료"),
                ("fg", "  · D-1: 수입증지 준비, 원서 첨부 확인"),
            ],
        ],
        long_hold=3,
    )

    s3 = Scene(
        "s3",
        "판단의 절반은 말하지 않기 — 중복·변경",
        "E03 DUPLICATE 침묵 · E07 변경 감지 후 재판정",
        "중요한 건 말하지 않는 판단입니다. 같은 공고가 다시 도착하면 문지기는 아무 말도 하지 않습니다. "
        "원장에 중복 한 줄만 남깁니다. 이미 지원한 건, 마감이 지난 건, 지금 목표와 다른 분야도 마찬가지입니다. "
        "대신 마감이 연장되면 다시 판단하고, 무엇이 바뀌었는지 카드에 적습니다.",
    )
    s3.states = anim(
        [
            [("dim", "$ python run.py --only E03        # 같은 공고가 다시 도착")],
            [
                ("dim", "$ python run.py --only E03        # 같은 공고가 다시 도착"),
                ("fg", "  run_gate(N02)  →  SILENT / DUPLICATE"),
                ("dim", "    G1_중복 [걸림] 같은 내용이 이미 처리됨 (2026-12-18, TOO_LATE)"),
            ],
            [
                ("dim", "$ python run.py --only E03        # 같은 공고가 다시 도착"),
                ("fg", "  run_gate(N02)  →  SILENT / DUPLICATE"),
                ("dim", "    G1_중복 [걸림] 같은 내용이 이미 처리됨 (2026-12-18, TOO_LATE)"),
                ("fg", "  write_decision(N02, SILENT)  → 원장 1줄"),
                ("green", "  (사용자에게 아무 말도 가지 않는다)"),
            ],
            [
                ("dim", "$ python run.py --only E03        # 같은 공고가 다시 도착"),
                ("fg", "  run_gate(N02)  →  SILENT / DUPLICATE"),
                ("dim", "    G1_중복 [걸림] 같은 내용이 이미 처리됨 (2026-12-18, TOO_LATE)"),
                ("fg", "  write_decision(N02, SILENT)  → 원장 1줄"),
                ("green", "  (사용자에게 아무 말도 가지 않는다)"),
                ("dim", ""),
                ("dim", "$ python run.py --only E07        # 마감이 연장된 공고"),
                ("yellow", "  run_gate(N06)  →  ACT"),
                ("yellow", "    변화 감지: 마감 2026-12-19 → 2026-12-31"),
                ("yellow", "              제출서류 4종 → 3종 · 이전 판정 TOO_LATE → 재판정"),
            ],
        ],
        long_hold=3,
    )

    s4 = Scene(
        "s4",
        "통제 — 승인 없이는 나가지 않는다",
        "E08 승인 거절 → outbox 0건 · E09 승인 → outbox 1건",
        "외부로 나가는 일은 승인 없이 일어나지 않습니다. 초안을 다 쓴 뒤 발송을 요청하고, 여기서 멈춥니다. "
        "거절하면 발송되지 않고, 거절 사실이 원장에 남습니다. 승인하면 그때 초안이 봉투가 됩니다.",
    )
    s4.states = anim(
        [
            [("fg", "  send_application(N07, portal)  →  ⏸ 승인 대기")],
            [
                ("fg", "  send_application(N07, portal)  →  ⏸ 승인 대기"),
                ("dim", '  {"action_requests":[{"name":"send_application",'),
                ("dim", '     "args":{"notice_id":"N07","recipient":"서울특별시 인재채용과"}}]}'),
            ],
            [
                ("fg", "  send_application(N07, portal)  →  ⏸ 승인 대기"),
                ("dim", '  {"action_requests":[{"name":"send_application",'),
                ("dim", '     "args":{"notice_id":"N07","recipient":"서울특별시 인재채용과"}}]}'),
                ("red", '  사용자: "직무수행계획서 초안을 먼저 보고 결정하겠다"'),
                ("red", "  → 거절 · outbox 0건 · 원장 APPLY_REJECTED"),
            ],
            [
                ("fg", "  send_application(N07, portal)  →  ⏸ 승인 대기"),
                ("dim", '  {"action_requests":[{"name":"send_application",'),
                ("dim", '     "args":{"notice_id":"N07","recipient":"서울특별시 인재채용과"}}]}'),
                ("red", '  사용자: "직무수행계획서 초안을 먼저 보고 결정하겠다"'),
                ("red", "  → 거절 · outbox 0건 · 원장 APPLY_REJECTED"),
                ("dim", ""),
                ("green", '  E09 사용자: "초안 확인함, 보내도 된다" → 승인'),
                ("green", "  → outbox/N08.json 저장 (초안 1,256자 그대로) · 원장 APPLIED"),
            ],
        ],
        long_hold=3,
    )

    s5 = Scene(
        "s5",
        "결과 — 13건 중 8건만 말을 건다",
        "말을 건 8건 / 침묵 6건 · 총 2분 58초 · 개인화 A/B",
        "오늘 열 개 이벤트, 삼 분 남짓. 열세 건 중 말을 건 건 여덟, 조용히 넘긴 건 여섯. "
        "목표를 창업지원으로 바꾸면 말수는 네 건으로 줄고, 창업 공고가 카드로 바뀝니다. "
        "같은 사람, 같은 자료, 목표 한 줄만 다릅니다.",
    )
    s5.states = anim(
        [
            [("dim", "이벤트 10건 · 공고 13건 · 177.6초 · 사용자 개입 0회")],
            [
                ("dim", "이벤트 10건 · 공고 13건 · 177.6초 · 사용자 개입 0회"),
                ("fg", ""),
                ("green", "  카드     ACT              8건  판단카드·체크리스트·지원초안"),
                ("dim", "     침묵   DUPLICATE        1건  같은 내용 재도착"),
                ("dim", "            ALREADY_HANDLED  1건  이미 지원한 사업"),
                ("dim", "            EXPIRED          1건  마감 지난 공고"),
                ("dim", "            OUT_OF_SCOPE     1건  지금 목표와 다른 분야"),
                ("dim", "            DAILY_CAP        2건  오늘 카드 수 초과"),
            ],
            [
                ("dim", "이벤트 10건 · 공고 13건 · 177.6초 · 사용자 개입 0회"),
                ("fg", ""),
                ("green", "  카드     ACT              8건  판단카드·체크리스트·지원초안"),
                ("dim", "  침묵     DUPLICATE        1건  같은 내용 재도착"),
                ("dim", "           ALREADY_HANDLED  1건  이미 지원한 사업"),
                ("dim", "           EXPIRED          1건  마감 지난 공고"),
                ("dim", "           OUT_OF_SCOPE     1건  지금 목표와 다른 분야"),
                ("dim", "           DAILY_CAP        2건  오늘 카드 수 초과"),
                ("fg", ""),
                ("cyan", "  개인화 A/B — goal 한 줄만 바꿔 같은 이벤트 재실행"),
                ("fg", "      employment        말을 건 8건 / 침묵 6건"),
                ("fg", "      startup_funding   말을 건 4건 / 침묵 10건"),
                ("yellow", "      → 창업 공고가 침묵에서 카드로 뒤집힌다"),
            ],
        ],
        long_hold=4,
    )

    s6 = Scene(
        "s6",
        "문지기 (Gatekeeper)",
        "github.com/CMS0911/gatekeeper · 고정 커밋 v1.0-submission",
        "읽지 않아도 되는 공고는 읽지 않게, 읽어야 하는 공고는 초안까지. 문지기였습니다.",
    )
    s6.states = anim(
        [
            [("blue", "문지기 (Gatekeeper)"), ("dim", "")],
            [
                ("blue", "문지기 (Gatekeeper)"),
                ("dim", "지원 공고 관문 비서 — LangChain Personal Agent Hackathon 2026"),
                ("fg", ""),
                ("fg", "  공고 13건 → 카드 8건 · 침묵 6건"),
                ("fg", "  판단은 코드가, 문장은 AI가, 발송은 승인 후에"),
            ],
            [
                ("blue", "문지기 (Gatekeeper)"),
                ("dim", "지원 공고 관문 비서 — LangChain Personal Agent Hackathon 2026"),
                ("fg", ""),
                ("fg", "  공고 13건 → 카드 8건 · 침묵 6건"),
                ("fg", "  판단은 코드가, 문장은 AI가, 발송은 승인 후에"),
                ("fg", ""),
                ("dim", "  github.com/CMS0911/gatekeeper      팀 최민서"),
            ],
        ],
        long_hold=3,
    )
    s1.figure = "하루 30~60분 → 0분"
    s2.figure = "D-10 · 통과 · 카드 3장"
    s3.figure = "말하지 않음 (SILENT)"
    s4.figure = "승인 후에만 발송"
    s5.figure = "말을 건 8건 / 침묵 6건"
    return [s1, s2, s3, s4, s5, s6]


def draw_frame(scene: Scene, lines: list[tuple[str, str]], index: int) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    title_font = ImageFont.truetype(SANS, 22)
    mono = ImageFont.truetype(MONO, 19)
    small = ImageFont.truetype(SANS, 17)

    # 상단 바
    d.rectangle([0, 0, W, 52], fill=BAR)
    for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([22 + i * 22, 20, 34 + i * 22, 32], fill=color)
    d.text((100, 15), scene.title, font=title_font, fill=FG)

    # 본문
    y = 92
    for color_name, text in lines:
        color = {"fg": FG, "dim": DIM, "green": GREEN, "yellow": YELLOW, "red": RED, "blue": BLUE, "cyan": CYAN}.get(
            color_name, FG
        )
        if y > H - 130:
            break
        if text:
            d.text((64, y), text, font=mono, fill=color)
        y += 30

    # 큰 숫자·키워드
    if scene.figure:
        big = ImageFont.truetype(SANS, 46)
        w = d.textlength(scene.figure, font=big)
        box = [64, 470, 64 + w + 56, 560]
        d.rounded_rectangle(box, radius=14, fill=(20, 27, 36), outline=(45, 58, 74), width=2)
        d.text((92, 494), scene.figure, font=big, fill=CYAN)

    # 자막 바
    d.rectangle([0, H - 84, W, H], fill=(9, 12, 17))
    d.text((64, H - 60), scene.caption, font=small, fill=(190, 200, 212))
    return img


def seconds(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
    )
    return float(out.stdout.strip())


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def make(scenes: list[Scene], out: Path, work: Path, fps: int = 25) -> None:
    segments: list[Path] = []
    for scene in scenes:
        assert scene.audio and scene.audio.exists(), f"{scene.key} 오디오 없음"
        total = seconds(scene.audio)
        frames = scene.states
        step = total / len(frames)
        scene_dir = work / scene.key
        scene_dir.mkdir(parents=True, exist_ok=True)
        listfile = scene_dir / "list.txt"
        rows = []
        for i, state in enumerate(frames):
            png = scene_dir / f"{i:03d}.png"
            draw_frame(scene, state, i).save(png)
            rows.append(f"file '{png}'\nduration {step:.3f}")
        rows.append(f"file '{scene_dir / f'{len(frames) - 1:03d}.png'}'\nduration 0.5")
        listfile.write_text("\n".join(rows) + "\n", encoding="utf-8")
        silent = scene_dir / "silent.mp4"
        run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listfile),
                "-fps_mode", "vfr", "-vf", f"fps={fps},format=yuv420p", "-c:v", "libx264", "-preset", "medium",
                str(silent),
            ]
        )
        with_audio = scene_dir / "av.mp4"
        run(
            [
                "ffmpeg", "-y", "-i", str(silent), "-i", str(scene.audio),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", str(with_audio),
            ]
        )
        segments.append(with_audio)

    concat = work / "concat.txt"
    concat.write_text("\n".join(f"file '{s}'" for s in segments) + "\n", encoding="utf-8")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(out)])
    print(f"{out} — {seconds(out):.1f}초")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs/문지기_데모.mp4"))
    ap.add_argument("--audio-dir", default=str(ROOT / "docs/audio"))
    args = ap.parse_args()
    scenes = build_scenes()
    audio_dir = Path(args.audio_dir)
    for scene in scenes:
        path = audio_dir / f"{scene.key}.mp3"
        scene.audio = path if path.exists() else None
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        make(scenes, out, Path(tmp))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
