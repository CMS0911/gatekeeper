"""도구 8개 — 읽기 4 / 판정 1 / 쓰기 2 / 외부 1.

설계 원칙:
- 읽기 도구만으로는 아무것도 바뀌지 않는다.
- `write_decision`은 게이트 판정 없이는 실행되지 않는다(판정 우회 금지).
- `write_card`는 판정이 ACT·NOT_RECOMMENDED일 때만 파일을 만든다(소음 금지).
- `send_application`은 외부로 나가는 유일한 도구이며, 승인(`interrupt_on`) 없이는 실행되지 않는다.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool, tool

from gatekeeper import render
from gatekeeper.config import Paths
from gatekeeper.gates import run_gates
from gatekeeper.models import Event, Notice, Profile, Verdict
from gatekeeper.store import Ledger

ALLOWED_CARD_KINDS = {"판단카드": "verdict", "체크리스트": "checklist", "지원초안": "draft"}


@dataclass
class Session:
    """한 실행(run)의 상태. 도구는 이 객체를 통해서만 바깥 세계를 만진다."""

    run_id: str
    paths: Paths
    profile: Profile
    notices: dict[str, Notice]
    ledger: Ledger
    calendar: dict[str, Any]
    today: date
    now: datetime
    event: Event | None = None
    batch_policy: dict[str, Any] | None = None
    verdicts: dict[str, Verdict] = field(default_factory=dict)
    subagent_reports: dict[str, str] = field(default_factory=dict)
    decisions: dict[str, dict[str, Any]] = field(default_factory=dict)
    cards: dict[str, list[str]] = field(default_factory=dict)
    cards_log: list[dict[str, str]] = field(default_factory=list)
    drafts: dict[str, Path] = field(default_factory=dict)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    outbox: list[dict[str, Any]] = field(default_factory=list)

    def log(self, name: str, args: dict[str, Any], result: str) -> None:
        self.tool_calls.append(
            {
                "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                "event_id": self.event.event_id if self.event else "",
                "tool": name,
                "args": args,
                "result": result,
            }
        )


def build_tools(session: Session) -> list[BaseTool]:
    @tool
    def get_profile() -> str:
        """사용자 프로필(대상·목표·선호)을 돌려준다. 판단의 기준이 되는 값이다."""
        result = json.dumps(session.profile.public_view(), ensure_ascii=False, indent=2)
        session.log("get_profile", {}, "프로필 반환")
        return result

    @tool
    def load_notice(notice_id: str) -> str:
        """공고 원문과 구조화된 자격·제출서류를 돌려준다. 원문 확인은 항상 여기서 시작한다."""
        notice = session.notices.get(notice_id)
        if notice is None:
            session.log("load_notice", {"notice_id": notice_id}, "없는 공고")
            return f"공고 '{notice_id}'를 찾을 수 없다. 있는 공고: {', '.join(sorted(session.notices))}"
        payload = {
            "notice_id": notice.notice_id,
            "title": notice.title,
            "organization": notice.organization,
            "url": notice.url,
            "category": notice.category,
            "source_type": notice.source_type,
            "deadline": notice.deadline.isoformat(),
            "collected_at": notice.collected_at,
            "requirements": notice.requirements,
            "requirements_verified": notice.requirements_verified,
            "eligibility": notice.eligibility.__dict__,
            "contact": notice.contact,
            "revision_note": notice.revision_note,
            "body_excerpt": notice.body_excerpt,
            "raw_text": notice.raw_text,
        }
        session.log("load_notice", {"notice_id": notice_id}, "원문 반환")
        return json.dumps(payload, ensure_ascii=False, indent=2)

    @tool
    def get_decision_history(canonical_key: str = "") -> str:
        """이전 판단·지원·보류 이력(원장)을 돌려준다. 인자를 비우면 최근 20건 전부."""
        rows = (
            session.ledger.history(canonical_key)
            if canonical_key
            else session.ledger.entries[-20:]
        )
        session.log("get_decision_history", {"canonical_key": canonical_key}, f"{len(rows)}건 반환")
        if not rows:
            return "이력 없음 — 처음 보는 공고다."
        return json.dumps(rows, ensure_ascii=False, indent=2)

    @tool
    def get_calendar_busy(from_date: str, to_date: str) -> str:
        """기간 내 사용자의 고정 일정(바쁜 시간)을 돌려준다. 준비 가능한 날을 셀 때 쓴다."""
        blocks = [
            b
            for b in session.calendar.get("busy", [])
            if from_date <= b.get("date", "") <= to_date
        ]
        session.log("get_calendar_busy", {"from_date": from_date, "to_date": to_date}, f"{len(blocks)}건")
        return json.dumps({"busy": blocks}, ensure_ascii=False, indent=2)

    @tool
    def run_gate(notice_id: str) -> str:
        """6개 판문을 실행해 판정(ACT / NOT_RECOMMENDED / SILENT)과 근거를 돌려준다.

        이 판정은 바꿀 수 없다. 에이전트는 판정에 따라 설명·체크리스트·초안만 쓴다.
        """
        notice = session.notices.get(notice_id)
        if notice is None:
            session.log("run_gate", {"notice_id": notice_id}, "없는 공고")
            return f"공고 '{notice_id}'를 찾을 수 없다."
        verdict = run_gates(
            notice,
            profile=session.profile,
            ledger=session.ledger,
            calendar=session.calendar,
            today=session.today,
            now=session.now,
            event_id=session.event.event_id if session.event else "",
            batch_policy=session.batch_policy,
        )
        session.verdicts[notice_id] = verdict
        session.log(
            "run_gate",
            {"notice_id": notice_id},
            f"{verdict.action}/{verdict.reason_code}",
        )
        return json.dumps(verdict.to_dict(), ensure_ascii=False, indent=2)

    @tool
    def submit_extraction(notice_id: str, table: str) -> str:
        """(요건심사관 전용) 원문 대조표를 제출한다. 메인 에이전트가 이 표를 받아 카드에 붙인다."""
        path = session.paths.run_dir / "extraction"
        path.mkdir(parents=True, exist_ok=True)
        event_key = session.event.event_id if session.event else "event"
        (path / f"{event_key}_{notice_id}.md").write_text(table, encoding="utf-8")
        session.subagent_reports[notice_id] = table
        session.log("submit_extraction", {"notice_id": notice_id}, f"대조표 {len(table)}자 제출")
        return f"대조표를 제출받았다({len(table)}자). 메인 에이전트가 판단카드에 붙인다."

    @tool
    def write_decision(notice_id: str, action: str, reason_code: str, note: str) -> str:
        """판단을 원장(ledger)에 기록한다. 카드를 만들지 않는 침묵도 반드시 여기 남긴다.

        action: ACT / NOT_RECOMMENDED / SILENT
        reason_code: ACT / DUPLICATE / ALREADY_HANDLED / EXPIRED / INELIGIBLE / TOO_LATE /
                     OUT_OF_SCOPE / DAILY_CAP
        """
        verdict = session.verdicts.get(notice_id)
        if verdict is None:
            session.log("write_decision", {"notice_id": notice_id}, "거부: 판정 없음")
            return "거부: 먼저 run_gate로 판정을 받아야 한다. 판정을 건너뛰고 기록할 수 없다."
        if action != verdict.action:
            session.log("write_decision", {"notice_id": notice_id}, "거부: 판정 불일치")
            return (
                f"거부: run_gate 판정은 {verdict.action}/{verdict.reason_code}이다. "
                f"판정과 다른 행동({action})은 기록할 수 없다."
            )
        if reason_code != verdict.reason_code:
            return (
                f"거부: 사유 코드는 {verdict.reason_code}이다. 다른 사유({reason_code})로 적을 수 없다."
            )
        entry = session.ledger.append(
            notice_id=notice_id,
            canonical_key=verdict.canonical_key,
            content_hash=verdict.content_hash,
            status={"ACT": "CARD", "NOT_RECOMMENDED": "CARD", "SILENT": "SILENT"}[action],
            reason_code=reason_code,
            summary=note,
            event_id=session.event.event_id if session.event else "",
            extra={
                "deadline": session.notices[notice_id].deadline.isoformat(),
                "requirements": session.notices[notice_id].requirements,
            },
        )
        session.decisions[notice_id] = entry
        session.log("write_decision", {"notice_id": notice_id, "action": action}, "원장 기록")
        return f"원장에 기록했다: {action}/{reason_code} — {note}"

    @tool
    def write_card(notice_id: str, kind: str, content: str) -> str:
        """산출물을 저장한다. kind: 판단카드 / 체크리스트 / 지원초안.

        침묵(SILENT) 판정에는 카드를 만들 수 없다. NOT_RECOMMENDED는 판단카드만 허용한다.
        """
        verdict = session.verdicts.get(notice_id)
        if verdict is None:
            session.log("write_card", {"notice_id": notice_id, "kind": kind}, "거부: 판정 없음")
            return "거부: 먼저 run_gate로 판정을 받아야 한다."
        if verdict.action == "SILENT":
            session.log("write_card", {"notice_id": notice_id, "kind": kind}, "거부: 침묵 판정")
            return (
                "거부: 판정이 SILENT다. 말하지 않기로 한 건에는 카드를 만들지 않는다. "
                "write_decision으로 침묵 사유만 남겨라."
            )
        if verdict.action == "NOT_RECOMMENDED" and kind != "판단카드":
            return "거부: 추천하지 않는 건에는 짧은 판단카드만 쓸 수 있다."
        wants_apply = bool(session.event and session.event.requested_action == "apply")
        if kind == "판단카드" and verdict.action == "ACT" and wants_apply:
            if notice_id not in session.subagent_reports:
                session.log("write_card", {"notice_id": notice_id, "kind": kind}, "거부: 원문 대조 없음")
                return (
                    "거부: 지원까지 요청받은 건은 판단카드 전에 원문 대조가 필요하다. "
                    "`task` 도구로 '요건심사관'에게 원문 대조를 맡겨라. "
                    "심사관이 submit_extraction으로 대조표를 제출하면 다시 호출하면 된다."
                )
        slug = ALLOWED_CARD_KINDS.get(kind)
        if slug is None:
            return f"거부: kind는 {', '.join(ALLOWED_CARD_KINDS)} 중 하나여야 한다."
        header = render.header(verdict, session.notices[notice_id], session.profile, kind)
        path = session.paths.cards_dir / f"{notice_id}_{slug}.md"
        path.write_text(header + "\n" + content.strip() + "\n", encoding="utf-8")
        session.cards.setdefault(notice_id, []).append(str(path.relative_to(session.paths.run_dir)))
        session.cards_log.append(
            {
                "event_id": session.event.event_id if session.event else "",
                "notice_id": notice_id,
                "path": str(path.relative_to(session.paths.run_dir)),
            }
        )
        session.log("write_card", {"notice_id": notice_id, "kind": kind}, f"저장 {path.name}")
        return f"저장했다: {path.relative_to(session.paths.run_dir)}"

    @tool
    def send_application(notice_id: str, channel: str, recipient: str) -> str:
        """지원서를 외부로 보낸다(외부 영향 행동). 승인 없이는 실행되지 않는다.

        보내는 본문은 앞서 카드로 저장한 '지원초안'이다. 초안이 없으면 실행되지 않는다.
        이 데모에서는 실제 전송 대신 outbox/ 폴더에 봉투 파일로 남긴다.
        channel: email / form / portal
        """
        verdict = session.verdicts.get(notice_id)
        if verdict is None or verdict.action != "ACT":
            session.log("send_application", {"notice_id": notice_id}, "거부: ACT 아님")
            return "거부: ACT 판정을 받은 건만 발송할 수 있다."
        if notice_id not in session.decisions:
            session.log("send_application", {"notice_id": notice_id}, "거부: 판단 기록 없음")
            return (
                "거부: 외부로 나가는 행동 전에 판단 기록이 원장에 있어야 한다. "
                "write_decision(notice_id, action, reason_code, note)을 먼저 남겨라."
            )
        draft_path = session.paths.cards_dir / f"{notice_id}_draft.md"
        if not draft_path.exists():
            session.log("send_application", {"notice_id": notice_id}, "거부: 초안 없음")
            return "거부: 지원초안이 없다. write_card로 '지원초안'을 먼저 저장해야 발송할 수 있다."
        body = draft_path.read_text(encoding="utf-8")
        envelope = {
            "notice_id": notice_id,
            "channel": channel,
            "recipient": recipient,
            "approved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "draft_file": str(draft_path.relative_to(session.paths.run_dir)),
            "body": body,
        }
        out_path = session.paths.outbox_dir / f"{notice_id}.json"
        out_path.write_text(json.dumps(envelope, ensure_ascii=False, indent=2), encoding="utf-8")
        session.outbox.append(envelope)
        session.ledger.append(
            notice_id=notice_id,
            canonical_key=verdict.canonical_key,
            content_hash=verdict.content_hash,
            status="APPLIED",
            reason_code="ACT",
            summary=f"승인 후 발송({channel}) — outbox/{out_path.name}",
            event_id=session.event.event_id if session.event else "",
        )
        session.log("send_application", {"notice_id": notice_id, "channel": channel}, "outbox 저장")
        return f"발송 완료(데모: outbox/{out_path.name} 저장)."

    return [
        get_profile,
        load_notice,
        get_decision_history,
        get_calendar_busy,
        run_gate,
        write_decision,
        write_card,
        send_application,
        submit_extraction,
    ]
