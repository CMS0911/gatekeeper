"""6개 판문(gate) — 결정적 판정.

말을 걸지 말지를 LLM에게 맡기지 않는다. 여섯 개 판문이 순서대로 판정하고,
LLM은 통과한 건에 대해서만 설명·체크리스트·초안을 쓴다.

G1 중복        같은 내용 지문이 이미 처리됨          → 침묵 DUPLICATE
G2 상태        이미 지원·제외로 끝난 건             → 침묵 ALREADY_HANDLED
G3 마감        마감이 지남                          → 침묵 EXPIRED
G4 자격        자격 조항 불충족                     → 추천 안 함 INELIGIBLE
G5 여유        남은 날 < 준비 소요일                → 추천 안 함 TOO_LATE
G6 정합        목표(goal)와 무관한 분야             → 침묵 OUT_OF_SCOPE
(세션) 일일 상한  하루에 말할 수 있는 건수 초과      → 침묵 DAILY_CAP
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from gatekeeper.models import GateResult, Notice, Profile, Verdict
from gatekeeper.rules import available_days, base_prep_days, check_eligibility
from gatekeeper.store import Ledger


def _delta(previous: dict[str, Any] | None, notice: Notice) -> list[dict[str, str]]:
    """이전에 처리한 판단과 지금 공고가 무엇이 달라졌는지."""
    if not previous:
        return []
    changes: list[dict[str, str]] = []
    if previous.get("deadline") and previous["deadline"] != notice.deadline.isoformat():
        changes.append(
            {
                "field": "마감",
                "before": str(previous["deadline"]),
                "after": notice.deadline.isoformat(),
            }
        )
    if previous.get("requirements") and previous["requirements"] != notice.requirements:
        changes.append(
            {
                "field": "제출서류",
                "before": ", ".join(previous["requirements"]),
                "after": ", ".join(notice.requirements),
            }
        )
    if previous.get("reason_code") and previous.get("reason_code") != "ACT":
        changes.append(
            {
                "field": "이전 판정",
                "before": str(previous["reason_code"]),
                "after": "재판정",
            }
        )
    return changes


def run_gates(
    notice: Notice,
    *,
    profile: Profile,
    ledger: Ledger,
    calendar: dict[str, Any],
    today: date,
    now: datetime,
    event_id: str = "",
    batch_policy: dict[str, Any] | None = None,
) -> Verdict:
    gates: list[GateResult] = []
    evidence: list[str] = []
    metrics: dict[str, Any] = {}

    # G1 중복 ------------------------------------------------------------
    duplicate = ledger.seen_content(notice.content_hash)
    if duplicate:
        gates.append(
            GateResult(
                "G1_중복",
                False,
                f"같은 내용이 이미 처리됨 ({duplicate['ts'][:10]}, {duplicate['reason_code']})",
                [f"원장: {duplicate['notice_id']} / {duplicate['content_hash']}"],
            )
        )
        return _finish(notice, "SILENT", "DUPLICATE", gates, evidence, metrics)
    gates.append(GateResult("G1_중복", True, "처음 보는 내용 지문", [f"hash {notice.content_hash}"]))

    # G2 상태 ------------------------------------------------------------
    handled = ledger.handled(notice.canonical_key)
    if handled:
        gates.append(
            GateResult(
                "G2_상태",
                False,
                f"이미 처리 완료 ({handled['status']}, {handled['ts'][:10]})",
                [f"원장: {handled['summary']}"],
            )
        )
        return _finish(notice, "SILENT", "ALREADY_HANDLED", gates, evidence, metrics)
    gates.append(GateResult("G2_상태", True, "미처리 건", []))

    # G3 마감 ------------------------------------------------------------
    if notice.deadline_date < today:
        gates.append(
            GateResult(
                "G3_마감",
                False,
                f"마감 경과 ({notice.deadline:%Y-%m-%d})",
                [f"기준일 {today.isoformat()}"],
            )
        )
        return _finish(notice, "SILENT", "EXPIRED", gates, evidence, metrics)
    days_left = (notice.deadline_date - today).days
    metrics["days_left"] = days_left
    gates.append(GateResult("G3_마감", True, f"마감 D-{days_left}", [f"마감 {notice.deadline:%Y-%m-%d %H:%M}"]))

    # G4 자격 ------------------------------------------------------------
    ok, failures, elig_evidence, needs_check = check_eligibility(notice, profile, today)
    evidence.extend(elig_evidence)
    if not ok:
        gates.append(GateResult("G4_자격", False, " / ".join(failures), failures))
        return _finish(
            notice, "NOT_RECOMMENDED", "INELIGIBLE", gates, evidence, metrics, needs_check=needs_check
        )
    gates.append(
        GateResult(
            "G4_자격",
            True,
            "자격 조항 충족" + (f" (확인 필요 {len(needs_check)}건)" if needs_check else ""),
            elig_evidence,
        )
    )

    # G5 여유 ------------------------------------------------------------
    required_days, basis = base_prep_days(notice)
    cap = available_days(calendar, today, notice.deadline_date, now, profile.daily_capacity_hours)
    metrics.update(
        {
            "required_prep_days": required_days,
            "prep_basis": basis,
            "usable_days": cap["usable_count"],
            "feasible_start": cap["usable_days"][0] if cap["usable_days"] else None,
        }
    )
    if cap["usable_count"] < required_days:
        gates.append(
            GateResult(
                "G5_여유",
                False,
                f"준비 소요 {required_days}일 > 손댈 수 있는 날 {cap['usable_count']}일",
                basis + [f"일정상 가능한 날: {', '.join(cap['usable_days']) or '없음'}"],
            )
        )
        return _finish(notice, "NOT_RECOMMENDED", "TOO_LATE", gates, evidence, metrics)
    gates.append(
        GateResult(
            "G5_여유",
            True,
            f"준비 {required_days}일 / 남은 사용 가능일 {cap['usable_count']}일",
            basis,
        )
    )

    # 세션 상한 (daily_batch 전용) ---------------------------------------
    if batch_policy and batch_policy.get("batch_id"):
        allowed = batch_policy.get("allowed") or []
        if notice.notice_id not in allowed:
            gates.append(
                GateResult(
                    "S_일일상한",
                    False,
                    f"오늘 말할 수 있는 {batch_policy.get('cap')}건을 넘김 — 다음 배치로 보류",
                    [f"오늘 카드 대상: {', '.join(allowed)}"],
                )
            )
            return _finish(notice, "SILENT", "DAILY_CAP", gates, evidence, metrics)
        gates.append(GateResult("S_일일상한", True, "오늘 카드 대상에 포함", []))

    # G6 정합 ------------------------------------------------------------
    priority = profile.category_priority()
    top = priority[:2]
    if notice.category not in top:
        gates.append(
            GateResult(
                "G6_정합",
                False,
                f"현재 목표 '{profile.goal}'와 무관한 분야({notice.category})",
                [f"우선 분야: {', '.join(top)}"],
            )
        )
        return _finish(notice, "SILENT", "OUT_OF_SCOPE", gates, evidence, metrics)
    gates.append(
        GateResult(
            "G6_정합",
            True,
            f"목표 '{profile.goal}'와 일치({notice.category})",
            [f"우선 분야: {', '.join(top)}"],
        )
    )

    delta = _delta(ledger.last_verdict(notice.canonical_key), notice)
    return _finish(
        notice,
        "ACT",
        "ACT",
        gates,
        evidence,
        metrics,
        delta=delta,
        needs_check=needs_check,
    )


def _finish(
    notice: Notice,
    action: str,
    reason: str,
    gates: list[GateResult],
    evidence: list[str],
    metrics: dict[str, Any],
    *,
    delta: list[dict[str, str]] | None = None,
    needs_check: list[str] | None = None,
) -> Verdict:
    summary = _summary(notice, action, reason, metrics)
    return Verdict(
        notice_id=notice.notice_id,
        canonical_key=notice.canonical_key,
        content_hash=notice.content_hash,
        action=action,  # type: ignore[arg-type]
        reason_code=reason,  # type: ignore[arg-type]
        summary=summary,
        gates=gates,
        evidence=evidence,
        metrics=metrics,
        delta=delta or [],
        needs_check=needs_check or [],
    )


_SUMMARY = {
    "DUPLICATE": "같은 공고가 이미 처리된 내용과 동일 — 말하지 않음",
    "ALREADY_HANDLED": "이미 지원·정리한 공고 — 말하지 않음",
    "EXPIRED": "마감이 지난 공고 — 기록만 남김",
    "INELIGIBLE": "자격 조항 불충족 — 추천하지 않음",
    "TOO_LATE": "준비 기간 부족 — 이번 회차는 추천하지 않음",
    "OUT_OF_SCOPE": "현재 목표와 무관한 분야 — 말하지 않음",
    "DAILY_CAP": "오늘 말할 건수 초과 — 다음 배치로 보류",
    "ACT": "지금 판단이 필요한 공고 — 카드 생성",
}


def _summary(notice: Notice, action: str, reason: str, metrics: dict[str, Any]) -> str:
    base = _SUMMARY.get(reason, reason)
    if reason == "ACT":
        return f"{base} (D-{metrics.get('days_left')}, 준비 {metrics.get('required_prep_days')}일)"
    return base


def rank_batch(
    notices: list[Notice],
    *,
    profile: Profile,
    ledger: Ledger,
    calendar: dict[str, Any],
    today: date,
    now: datetime,
    cap: int,
) -> list[str]:
    """일일 배치에서 '오늘 말할 순서'를 결정적으로 정한다.

    정렬: 마감 임박 → 목표 우선순위 → 제출서류 적은 순.
    게이트를 통과하지 못하는 건은 후보에서 빠진다.
    """
    priority = profile.category_priority()
    scored: list[tuple[tuple[int, int, int, str], str]] = []
    for notice in notices:
        probe = run_gates(
            notice,
            profile=profile,
            ledger=ledger,
            calendar=calendar,
            today=today,
            now=now,
            batch_policy=None,
        )
        if probe.action != "ACT":
            continue
        days_left = probe.metrics.get("days_left", 999)
        rank = priority.index(notice.category) if notice.category in priority else 9
        scored.append(((days_left, rank, len(notice.requirements), notice.notice_id), notice.notice_id))
    scored.sort()
    return [notice_id for _, notice_id in scored[:cap]]
