"""자격 조항 대조(G4)와 준비 소요일 산정(G5) — 순수 함수.

판정 규칙은 여기서만 바뀐다. LLM은 이 값을 읽고 설명·초안을 쓸 뿐, 통과/불통과를
새로 만들 수 없다.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from gatekeeper.models import Eligibility, Notice, Profile

# 서류별 작성 부담(일). 하루 2시간을 쓰는 직장인 기준의 보수적 추정.
#   양식 0.5 · 자기소개서 1 · 증명서 1 · 계획서 2 · 포트폴리오/발표자료 1.5 · 동의서 0
_DOC_WEIGHTS = (
    ("직무수행계획서", 2.0),
    ("사업계획서", 2.0),
    ("기획서", 2.0),
    ("포트폴리오", 1.5),
    ("발표자료", 1.5),
    ("영상", 1.5),
    ("자기소개서", 1.0),
    ("증명서", 1.0),
    ("초본", 1.0),
    ("성적", 1.0),
    ("동의서", 0.0),
    ("응시원서", 0.5),
    ("신청서", 0.5),
    ("이력서", 0.5),
)


def doc_weight(req: str) -> float:
    for hint, weight in _DOC_WEIGHTS:
        if hint in req:
            return weight
    return 1.0


def base_prep_days(notice: Notice) -> tuple[int, list[str]]:
    """서류 구성으로 '며칠 전에 시작해야 하는가'를 계산한다."""
    import math

    total = sum(doc_weight(req) for req in notice.requirements)
    days = max(1, math.ceil(total))
    basis = [
        f"제출서류 {len(notice.requirements)}종 → 작성 부담 {total:g}일 → 준비 {days}일 필요",
    ]
    heavy = [r for r in notice.requirements if doc_weight(r) >= 2.0]
    if heavy:
        basis.append("작성 부담 큰 서류: " + ", ".join(heavy))
    return days, basis


def _hours_free(busy: list[dict[str, Any]], day: date, day_start_hour: int = 9, day_end_hour: int = 21) -> float:
    """그날 09~21시 중 일정이 비어 있는 시간(시간)."""
    window_start = datetime.combine(day, datetime.min.time()).replace(hour=day_start_hour)
    window_end = datetime.combine(day, datetime.min.time()).replace(hour=day_end_hour)
    free = (window_end - window_start).total_seconds() / 3600
    for block in busy:
        if block.get("date") != day.isoformat():
            continue
        start = datetime.fromisoformat(f"{block['date']}T{block['start']}")
        end = datetime.fromisoformat(f"{block['date']}T{block['end']}")
        overlap_start = max(start, window_start)
        overlap_end = min(end, window_end)
        if overlap_end > overlap_start:
            free -= (overlap_end - overlap_start).total_seconds() / 3600
    return max(free, 0.0)


def available_days(
    calendar: dict[str, Any],
    start: date,
    deadline: date,
    now: datetime,
    daily_capacity_hours: float,
) -> dict[str, Any]:
    """오늘부터 마감일 전날까지 '실제로 손댈 수 있는 날'을 센다."""
    busy = calendar.get("busy", [])
    usable: list[str] = []
    day = start
    while day < deadline:
        free = _hours_free(busy, day)
        # 오늘이면 남은 시간만 인정한다.
        if day == start and now.date() == day and now.hour < 21:
            remaining = (21 - max(now.hour, 9)) * 1.0
            free = min(free, max(remaining, 0.0))
        if free >= daily_capacity_hours:
            usable.append(day.isoformat())
        day += timedelta(days=1)
    return {
        "usable_days": usable,
        "usable_count": len(usable),
        "busy_days": sorted({b["date"] for b in busy if b.get("date", "") >= start.isoformat()}),
    }


def check_eligibility(
    notice: Notice,
    profile: Profile,
    base_date: date,
) -> tuple[bool, list[str], list[str], list[str]]:
    """자격 조항 대조.

    반환: (통과 여부, 실패 사유 목록, 근거 목록, 확인 필요 목록)
    확인되지 않은 조항은 '불통과'로 만들지 않는다. 대신 확인 필요로 남긴다.
    """
    elig: Eligibility = notice.eligibility
    failures: list[str] = []
    evidence: list[str] = []
    needs_check: list[str] = list(elig.verification_needed)

    age = profile.age_on(base_date)
    if elig.age_max is not None:
        if age > elig.age_max:
            failures.append(f"연령 초과 — 공고 만 {elig.age_max}세 이하, 신청자 만 {age}세")
        evidence.append(f"연령: 만 {elig.age_max}세 이하 (신청자 {age}세)")
    if elig.age_min is not None:
        if age < elig.age_min:
            failures.append(f"연령 미달 — 공고 만 {elig.age_min}세 이상, 신청자 만 {age}세")

    if elig.business_registered_required is True:
        if not profile.business_registered:
            failures.append("사업자등록 필수 — 신청자는 미등록(예비창업자)")
        evidence.append("사업자등록: 보유 필수")
    elif elig.business_registered_required is False:
        if profile.business_registered:
            failures.append("사업자등록이 있으면 신청 불가 — 신청자는 등록 상태")
        evidence.append("사업자등록: 미보유자 대상")

    if elig.employment_status:
        allowed = elig.employment_status
        if allowed and profile.employment_status not in allowed:
            failures.append(
                f"신분 조건 불일치 — 공고 {'/'.join(allowed)} 대상, 신청자 '{profile.employment_status}'"
            )
        evidence.append(f"신분: {'/'.join(allowed)}")

    if elig.region:
        if not any(region in profile.region for region in elig.region):
            failures.append(f"지역 조건 불일치 — 공고 {'/'.join(elig.region)}, 신청자 {profile.region}")
        evidence.append(f"지역: {'/'.join(elig.region)}")

    if elig.team_size_max is not None and profile.team_size > elig.team_size_max:
        failures.append(f"팀 규모 초과 — 공고 {elig.team_size_max}인 이하, 신청자 {profile.team_size}인")
        evidence.append(f"팀 규모: {elig.team_size_max}인 이하")

    if elig.career_min_years is not None:
        if profile.career_years < elig.career_min_years:
            failures.append(
                f"경력 미달 — 공고 {elig.career_min_years}년 이상, 신청자 {profile.career_years}년"
            )
        evidence.append(f"경력: {elig.career_min_years}년 이상")

    if elig.student_only:
        failures.append("재학생 전용 — 신청자는 학생 신분 아님")
        evidence.append("신분: 재학생 전용")

    evidence.extend(elig.clauses)
    return (not failures), failures, evidence, needs_check
