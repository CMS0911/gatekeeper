"""산출물 머리글 — 판정 사실은 코드가 쓰고, 문장만 LLM이 쓴다.

카드 맨 위의 판정·근거·지표는 `gates.py`의 계산 결과를 그대로 옮긴다. 그래서 LLM이
근거를 지어내도 카드 머리글과 어긋나므로 바로 드러난다.
"""

from __future__ import annotations

from gatekeeper.models import Notice, Profile, Verdict

_ACTION_LABEL = {
    "ACT": "지금 판단 필요 (ACT)",
    "NOT_RECOMMENDED": "추천하지 않음 (NOT_RECOMMENDED)",
    "SILENT": "말하지 않음 (SILENT)",
}


def header(verdict: Verdict, notice: Notice, profile: Profile, kind: str) -> str:
    m = verdict.metrics
    lines = [
        f"# [{kind}] {notice.title}",
        "",
        f"- 판정: **{_ACTION_LABEL[verdict.action]}** · 사유 `{verdict.reason_code}`",
        f"- 공고: {notice.organization} · 마감 {notice.deadline:%Y-%m-%d %H:%M} · 분야 {notice.category}",
        f"- 출처: {notice.url} (수집 {notice.collected_at}, 유형 {notice.source_type})",
        f"- 사용자 기준: {profile.name} · {profile.region} · 만 {profile.age_on(notice.deadline_date)}세 · "
        f"목표 {profile.goal} · 사업자등록 {'있음' if profile.business_registered else '없음'}",
    ]
    if m:
        parts = []
        if "days_left" in m:
            parts.append(f"마감 D-{m['days_left']}")
        if "required_prep_days" in m:
            parts.append(f"준비 소요 {m['required_prep_days']}일")
        if "usable_days" in m:
            parts.append(f"손댈 수 있는 날 {m['usable_days']}일")
        if m.get("feasible_start"):
            parts.append(f"시작 가능일 {m['feasible_start']}")
        if parts:
            lines.append(f"- 계산: {' · '.join(parts)}")
    if verdict.delta:
        lines.append("- 변화 감지: " + "; ".join(
            f"{d['field']} {d['before']} → {d['after']}" for d in verdict.delta
        ))
    if verdict.needs_check:
        lines.append("- 원문 확인 필요: " + "; ".join(verdict.needs_check))
    lines.append("")
    lines.append("## 판정 근거")
    for gate in verdict.gates:
        mark = "통과" if gate.passed else "걸림"
        lines.append(f"- `{gate.gate}` [{mark}] {gate.reason}")
    if verdict.evidence:
        lines.append("")
        lines.append("## 근거 조항·이력")
        for item in verdict.evidence:
            lines.append(f"- {item}")
    lines.append("")
    lines.append("---")
    lines.append("")
    return "\n".join(lines)


def checklist_skeleton(verdict: Verdict, notice: Notice, today_iso: str) -> str:
    """체크리스트의 뼈대(날짜 칸). LLM은 칸을 채우고, 뼈대는 코드가 만든다."""
    m = verdict.metrics
    lines = [
        f"오늘({today_iso}) 할 일 / D-일자별 준비 / 필요 서류({len(notice.requirements)}종)",
        f"- D-{m.get('days_left')} 마감: {notice.deadline:%Y-%m-%d %H:%M}",
        f"- 시작 가능일: {m.get('feasible_start')}",
        "- 제출서류: " + ", ".join(notice.requirements),
    ]
    return "\n".join(lines)
