"""자료 구조 — 공고(Notice), 프로필(Profile), 이벤트(Event), 판정(Verdict).

판정 결과(action/reason_code)는 이 파일의 Literal로 고정한다.
LLM은 이 값을 새로 만들 수 없고, `gates.py`의 결정적 함수만 만든다.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal

Action = Literal["ACT", "NOT_RECOMMENDED", "SILENT"]

ReasonCode = Literal[
    "ACT",
    "DUPLICATE",
    "ALREADY_HANDLED",
    "EXPIRED",
    "INELIGIBLE",
    "TOO_LATE",
    "OUT_OF_SCOPE",
    "DAILY_CAP",
]

EventType = Literal["notice_arrived", "notice_updated", "daily_batch"]

SILENT_CODES: frozenset[str] = frozenset(
    {"DUPLICATE", "ALREADY_HANDLED", "EXPIRED", "OUT_OF_SCOPE", "DAILY_CAP"}
)


def parse_dt(value: str) -> datetime:
    """ISO 문자열 → KST aware datetime. 날짜만 있으면 그날 23:59로 본다."""
    from gatekeeper.config import KST

    v = value.strip()
    if len(v) == 10:
        return datetime.fromisoformat(v).replace(hour=23, minute=59, tzinfo=KST)
    dt = datetime.fromisoformat(v)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=KST)
    return dt.astimezone(KST)


@dataclass
class Eligibility:
    """공고문 자격 조항을 구조화한 것. None = 해당 조건 없음(또는 확인 안 됨)."""

    age_max: int | None = None
    age_min: int | None = None
    business_registered_required: bool | None = None
    employment_status: list[str] | None = None  # 허용되는 신분: 미취업자, 재직자, 예비창업자 …
    region: list[str] | None = None
    team_size_max: int | None = None
    career_min_years: float | None = None
    student_only: bool | None = None
    clauses: list[str] = field(default_factory=list)  # 원문 인용
    verification_needed: list[str] = field(default_factory=list)  # 원문 대조 필요 항목

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> "Eligibility":
        raw = raw or {}
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in raw.items() if k in known})


@dataclass
class Notice:
    notice_id: str
    title: str
    organization: str
    url: str
    canonical_key: str
    category: str  # employment | startup_funding | competition | training
    deadline: datetime
    collected_at: str
    source_type: str  # public_notice | synthetic_sample
    eligibility: Eligibility
    requirements: list[str] = field(default_factory=list)
    requirements_verified: bool = True
    body_excerpt: str = ""
    raw_text: str = ""
    contact: str = ""
    version: int = 1
    revision_note: str = ""

    @property
    def deadline_date(self) -> date:
        return self.deadline.date()

    @property
    def content_hash(self) -> str:
        """공고 내용 지문 — 중복 판정(G1)의 근거. 마감·서류가 바뀌면 값이 달라진다."""
        payload = json.dumps(
            {
                "title": self.title,
                "deadline": self.deadline.isoformat(),
                "requirements": self.requirements,
                "eligibility": self.eligibility.__dict__,
                "raw_text": self.raw_text,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Notice":
        data = dict(raw)
        data["deadline"] = parse_dt(data["deadline"])
        data["eligibility"] = Eligibility.from_dict(data.get("eligibility"))
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})

    def summary_row(self) -> str:
        return (
            f"{self.notice_id} | {self.title} | {self.organization} | "
            f"마감 {self.deadline:%Y-%m-%d %H:%M} | {self.category}"
        )


@dataclass
class Profile:
    name: str
    birth_date: date
    region: str
    career_summary: str
    career_years: float
    business_registered: bool
    employment_status: str
    team_size: int
    goal: str  # employment | startup_funding
    preferences: dict[str, Any] = field(default_factory=dict)

    def age_on(self, base: date) -> int:
        return (
            base.year
            - self.birth_date.year
            - ((base.month, base.day) < (self.birth_date.month, self.birth_date.day))
        )

    def category_priority(self) -> list[str]:
        default = (
            ["employment", "competition", "training", "startup_funding"]
            if self.goal == "employment"
            else ["startup_funding", "competition", "training", "employment"]
        )
        return self.preferences.get("category_priority", default)

    @property
    def min_prep_days(self) -> int:
        return int(self.preferences.get("min_prep_days", 2))

    @property
    def max_items_per_day(self) -> int:
        return int(self.preferences.get("max_items_per_day", 3))

    @property
    def daily_capacity_hours(self) -> float:
        return float(self.preferences.get("daily_capacity_hours", 2.0))

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Profile":
        data = dict(raw)
        data["birth_date"] = date.fromisoformat(data["birth_date"])
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})

    def public_view(self) -> dict[str, Any]:
        """도구가 LLM에 돌려주는 프로필 — 생년월일 원본 대신 만 나이를 준다."""
        return {
            "name": self.name,
            "age": f"{self.age_on(date.today())}세(생년 기준)",
            "region": self.region,
            "career": self.career_summary,
            "career_years": self.career_years,
            "business_registered": self.business_registered,
            "employment_status": self.employment_status,
            "team_size": self.team_size,
            "goal": self.goal,
            "preferences": self.preferences,
        }


@dataclass
class Event:
    event_id: str
    type: EventType
    notice_id: str | None = None
    received_at: str = ""
    requested_action: str = "decide"  # decide | apply
    approval: dict[str, Any] = field(default_factory=dict)  # {"mode": "approve|reject", "reason": ...}
    notice_ids: list[str] = field(default_factory=list)  # daily_batch
    batch_id: str | None = None
    previous_content_hash: str | None = None
    note: str = ""

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Event":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        data = {k: v for k, v in raw.items() if k in known}
        data.setdefault("event_id", raw.get("event_id", "event"))
        return cls(**data)


@dataclass
class GateResult:
    gate: str
    passed: bool
    reason: str
    evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "gate": self.gate,
            "passed": self.passed,
            "reason": self.reason,
            "evidence": self.evidence,
        }


@dataclass
class Verdict:
    notice_id: str
    canonical_key: str
    content_hash: str
    action: Action
    reason_code: ReasonCode
    summary: str
    gates: list[GateResult] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    delta: list[dict[str, str]] = field(default_factory=list)
    needs_check: list[str] = field(default_factory=list)

    @property
    def is_silent(self) -> bool:
        return self.action == "SILENT"

    def to_dict(self) -> dict[str, Any]:
        return {
            "notice_id": self.notice_id,
            "canonical_key": self.canonical_key,
            "content_hash": self.content_hash,
            "action": self.action,
            "reason_code": self.reason_code,
            "summary": self.summary,
            "gates": [g.to_dict() for g in self.gates],
            "evidence": self.evidence,
            "metrics": self.metrics,
            "delta": self.delta,
            "needs_check": self.needs_check,
        }
