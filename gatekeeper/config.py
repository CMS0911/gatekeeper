"""실행 설정 — 경로·모델·환경변수."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
EVENT_DIR = EVENTS_DIR = REPO_ROOT / "events"
RUNS_DIR = REPO_ROOT / "runs"

# 실행 모델. `provider:model` 형식 (LangChain init_chat_model).
DEFAULT_MODEL = os.environ.get("GATEKEEPER_MODEL", "google_genai:gemini-3.5-flash-lite")


def today_kst() -> date:
    """판정 기준일(오늘, KST). `GATEKEEPER_TODAY=YYYY-MM-DD`로 고정 재현할 수 있다."""
    fixed = os.environ.get("GATEKEEPER_TODAY")
    if fixed:
        return date.fromisoformat(fixed)
    return datetime.now(KST).date()


@dataclass(frozen=True)
class Paths:
    """한 실행이 읽고 쓰는 경로 묶음."""

    data_dir: Path
    run_dir: Path
    notices_dir: Path
    outbox_dir: Path
    cards_dir: Path
    batches_dir: Path

    @classmethod
    def build(cls, data_dir: Path, run_dir: Path) -> "Paths":
        return cls(
            data_dir=data_dir,
            run_dir=run_dir,
            notices_dir=data_dir / "notices",
            outbox_dir=run_dir / "outbox",
            cards_dir=run_dir / "cards",
            batches_dir=run_dir / "events",
        )

    def ensure(self) -> None:
        for p in (self.run_dir, self.outbox_dir, self.cards_dir, self.batches_dir):
            p.mkdir(parents=True, exist_ok=True)
