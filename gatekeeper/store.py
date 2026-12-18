"""파일 저장소 — 공고·프로필·일정·판단 원장(ledger).

모든 상태는 JSON/JSONL 파일이다. 데이터베이스가 없으므로 심사위원이 폴더만 열어도
"왜 그렇게 판단했는지"를 그대로 따라갈 수 있다.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from gatekeeper.models import Notice, Profile, Verdict


def _read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def load_profile(path: Path) -> Profile:
    return Profile.from_dict(_read_json(path))


def load_notices(notices_dir: Path) -> dict[str, Notice]:
    notices: dict[str, Notice] = {}
    for path in sorted(notices_dir.glob("*.json")):
        notice = Notice.from_dict(_read_json(path))
        notices[notice.notice_id] = notice
    return notices


def load_calendar(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"timezone": "Asia/Seoul", "busy": []}
    return _read_json(path)


class Ledger:
    """판단 원장. '말한 것'뿐 아니라 '말하지 않은 것'도 남긴다(침묵 원장)."""

    def __init__(self, path: Path, run_id: str = ""):
        self.path = path
        self.run_id = run_id
        self.entries: list[dict[str, Any]] = []
        path.parent.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_seed(cls, seed: Path, path: Path, run_id: str = "") -> "Ledger":
        ledger = cls(path, run_id=run_id)
        if seed.exists():
            for line in seed.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    ledger.entries.append(json.loads(line))
        path.write_text("", encoding="utf-8")
        for entry in ledger.entries:
            ledger._append_raw(entry)
        return ledger

    def _append_raw(self, entry: dict[str, Any]) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def append(
        self,
        *,
        notice_id: str,
        canonical_key: str,
        content_hash: str,
        status: str,
        reason_code: str,
        summary: str,
        event_id: str = "",
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry = {
            "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
            "run_id": self.run_id,
            "event_id": event_id,
            "notice_id": notice_id,
            "canonical_key": canonical_key,
            "content_hash": content_hash,
            "status": status,
            "reason_code": reason_code,
            "summary": summary,
        }
        if extra:
            entry.update(extra)
        self.entries.append(entry)
        self._append_raw(entry)
        return entry

    # --- 조회 -------------------------------------------------------------
    def history(self, canonical_key: str | None = None) -> list[dict[str, Any]]:
        if canonical_key is None:
            return list(self.entries)
        return [e for e in self.entries if e.get("canonical_key") == canonical_key]

    def seen_content(self, content_hash: str) -> dict[str, Any] | None:
        """같은 내용 지문을 이미 처리했는가 (G1 중복)."""
        for entry in self.entries:
            if entry.get("content_hash") == content_hash and entry.get("status") != "NOTE":
                return entry
        return None

    def handled(self, canonical_key: str) -> dict[str, Any] | None:
        """이미 지원·제외로 끝난 건인가 (G2)."""
        for entry in reversed(self.entries):
            if entry.get("canonical_key") != canonical_key:
                continue
            if entry.get("status") in {"APPLIED", "DISMISSED", "APPLY_REJECTED"}:
                return entry
        return None

    def last_verdict(self, canonical_key: str) -> dict[str, Any] | None:
        for entry in reversed(self.entries):
            if entry.get("canonical_key") == canonical_key:
                return entry
        return None

    def record_verdict(self, verdict: Verdict, event_id: str) -> dict[str, Any]:
        """게이트 판정을 원장에 남긴다. 침묵도 한 줄로 남는다."""
        status = {
            "ACT": "CARD",
            "NOT_RECOMMENDED": "CARD",
            "SILENT": "SILENT",
        }[verdict.action]
        return self.append(
            notice_id=verdict.notice_id,
            canonical_key=verdict.canonical_key,
            content_hash=verdict.content_hash,
            status=status,
            reason_code=verdict.reason_code,
            summary=verdict.summary,
            event_id=event_id,
        )
