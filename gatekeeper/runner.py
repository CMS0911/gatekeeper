"""이벤트 재생 하네스 — 로컬 이벤트를 순서대로 먹여 에이전트를 돌린다.

한 번의 실행(run)은 폴더 하나를 만든다.
    runs/<run_id>/
        ledger.jsonl            침묵까지 남는 판단 원장
        events/<n>_<id>/        이벤트 원본·판정·검증·대화 요약
        cards/                  판단카드·체크리스트·지원초안
        outbox/                 승인 후 발송된 봉투(데모: 실제 전송 없음)
        trace.json              LangSmith 없이도 남는 도구 호출 기록
        SUMMARY.md              이 실행에서 말한 것/말하지 않은 것
"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from gatekeeper import gates as gates_mod
from gatekeeper.config import DATA_DIR, DEFAULT_MODEL, EVENTS_DIR, RUNS_DIR, Paths, today_kst, KST
from gatekeeper.models import Event, Notice, Verdict
from gatekeeper.store import Ledger, load_calendar, load_notices, load_profile
from gatekeeper.tools import Session


# --------------------------------------------------------------------------
# 대화 기록 유틸
# --------------------------------------------------------------------------
def _msg_to_dict(msg: Any) -> dict[str, Any]:
    if isinstance(msg, dict):
        return msg
    role = getattr(msg, "type", type(msg).__name__)
    content = getattr(msg, "content", "")
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") if isinstance(part, dict) else str(part) for part in content
        )
    row: dict[str, Any] = {"role": role, "content": str(content)[:4000]}
    tool_calls = getattr(msg, "tool_calls", None)
    if tool_calls:
        row["tool_calls"] = [
            {"name": call.get("name"), "args": call.get("args")} for call in tool_calls
        ]
    name = getattr(msg, "name", None)
    if name:
        row["name"] = name
    return row


def _interrupt_list(result: Any) -> list[Any]:
    raw = None
    if isinstance(result, dict):
        raw = result.get("__interrupt__")
    if raw is None:
        raw = getattr(result, "interrupts", None)
    return list(raw or [])


# --------------------------------------------------------------------------
# 이벤트 → 사용자 메시지
# --------------------------------------------------------------------------
def build_message(event: Event, notices: dict[str, Notice]) -> str:
    when = event.received_at or datetime.now(KST).isoformat(timespec="minutes")
    if event.type == "notice_arrived":
        notice = notices[event.notice_id or ""]
        head = (
            f"[이벤트] 새 공고 도착 ({when})\n"
            f"공고 ID: {event.notice_id}\n"
            f"제목: {notice.title} / {notice.organization}\n"
            f"요청: {'판단 후 지원초안 작성과 발송(승인 필요)' if event.requested_action == 'apply' else '판단만'}\n"
            f"먼저 run_gate로 판정하고, 판정에 따라 행동해라."
            + (
                "\n초안을 다 썼으면 send_application을 호출해라. 승인 여부는 시스템이 묻는다."
                if event.requested_action == "apply"
                else ""
            )
        )
        return head
    if event.type == "notice_updated":
        notice = notices[event.notice_id or ""]
        return (
            f"[이벤트] 공고 변경 도착 ({when})\n"
            f"공고 ID: {event.notice_id}\n"
            f"변경 내용: {notice.revision_note}\n"
            f"이전에 이 공고를 어떻게 처리했는지 이력에서 확인하고, 다시 판정해라. "
            f"달라진 것이 있으면 카드에 무엇이 바뀌었는지 적어라."
        )
    if event.type == "daily_batch":
        rows = "\n".join(f"- {nid}: {notices[nid].title}" for nid in event.notice_ids)
        return (
            f"[이벤트] 일일 배치 ({when})\n"
            f"오늘 도착한 공고 {len(event.notice_ids)}건:\n{rows}\n"
            f"건별로 run_gate로 판정해라. 말할 건수는 하루 상한 규칙이 정한다."
        )
    return f"[이벤트] {event.type}"


# --------------------------------------------------------------------------
# 실행
# --------------------------------------------------------------------------
def run(
    data_dir: Path,
    events_dir: Path,
    out_root: Path,
    profile_path: Path,
    *,
    approval_default: str = "none",
    dry_run: bool = False,
    model: str | None = None,
    tag: str = "",
    run_id: str | None = None,
    only: list[str] | None = None,
) -> Path:
    today = today_kst()
    now = datetime.now(KST)
    run_id = run_id or f"{now:%Y-%m-%dT%H-%M}_{tag or 'run'}"
    run_dir = out_root / run_id
    if run_dir.exists():
        shutil.rmtree(run_dir)
    paths = Paths.build(data_dir, run_dir)
    paths.ensure()

    profile = load_profile(profile_path)
    notices = load_notices(data_dir / "notices")
    calendar = load_calendar(data_dir / "calendar.json")
    ledger = Ledger.from_seed(data_dir / "ledger.seed.jsonl", run_dir / "ledger.jsonl", run_id)

    session = Session(
        run_id=run_id,
        paths=paths,
        profile=profile,
        notices=notices,
        ledger=ledger,
        calendar=calendar,
        today=today,
        now=now,
    )

    event_files = sorted(events_dir.glob("*.json"))
    events = [Event.from_dict(json.loads(p.read_text(encoding="utf-8"))) for p in event_files]
    if only:
        events = [e for e in events if e.event_id in set(only)]

    agent = None
    if not dry_run:
        from gatekeeper.agent import build_agent

        agent = build_agent(session, model=model)

    records: list[dict[str, Any]] = []
    for index, event in enumerate(events, start=1):
        folder = paths.batches_dir / f"{index:02d}_{event.event_id}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "event.json").write_text(
            json.dumps(event.__dict__, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        session.event = event
        record: dict[str, Any] = {"event_id": event.event_id, "type": event.type}

        targets = event.notice_ids if event.type == "daily_batch" else [event.notice_id]
        targets = [t for t in targets if t]

        # 세션 상한(일일 배치)
        session.batch_policy = None
        if event.type == "daily_batch":
            allowed = gates_mod.rank_batch(
                [notices[t] for t in targets],
                profile=profile,
                ledger=ledger,
                calendar=calendar,
                today=today,
                now=now,
                cap=profile.max_items_per_day,
            )
            session.batch_policy = {
                "batch_id": event.batch_id or event.event_id,
                "cap": profile.max_items_per_day,
                "allowed": allowed,
            }
            record["batch_policy"] = session.batch_policy

        # 기대 판정(러너가 에이전트보다 먼저 계산) — 사후 정합성 검사 기준
        expected: dict[str, Verdict] = {}
        for notice_id in targets:
            expected[notice_id] = gates_mod.run_gates(
                notices[notice_id],
                profile=profile,
                ledger=ledger,
                calendar=calendar,
                today=today,
                now=now,
                event_id=event.event_id,
                batch_policy=session.batch_policy,
            )
        (folder / "expected_verdict.json").write_text(
            json.dumps({k: v.to_dict() for k, v in expected.items()}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        if dry_run:
            for notice_id, verdict in expected.items():
                ledger.record_verdict(verdict, event.event_id)
            record["verdicts"] = {k: v.to_dict() for k, v in expected.items()}
            records.append(record)
            verdict_line = " / ".join(f"{k}:{v.action}/{v.reason_code}" for k, v in expected.items())
            print(f"  [{event.event_id}] {verdict_line} (dry-run)", flush=True)
            continue

        message = build_message(event, notices)
        (folder / "prompt.md").write_text(message, encoding="utf-8")
        thread = {"configurable": {"thread_id": f"{run_id}:{event.event_id}"},
                  "metadata": {"gatekeeper_run": run_id, "event_id": event.event_id},
                  "run_name": f"{event.event_id}"}

        started = datetime.now()
        result = agent.invoke({"messages": [{"role": "user", "content": message}]}, thread)
        messages = list(result.get("messages", [])) if isinstance(result, dict) else []

        # 지원까지 요청받은 건은 발송 시도(send_application)까지 가야 완료다.
        # 모델이 카드만 쓰고 멈추면 한 번만 다시 요청한다(승인 여부는 시스템이 묻는다).
        wants_apply = event.requested_action == "apply"
        act_targets = [nid for nid, v in expected.items() if v.action == "ACT"]
        if wants_apply and act_targets and not _interrupt_list(result):
            nudge = (
                "아직 send_application을 호출하지 않았다. 이 요청은 초안 작성과 발송까지다. "
                f"send_application(notice_id='{act_targets[0]}', channel='portal', recipient='<기관 담당자>')을 "
                "지금 호출해라. 승인 여부는 시스템이 묻는다."
            )
            result = agent.invoke({"messages": [{"role": "user", "content": nudge}]}, thread)
            messages = list(result.get("messages", [])) if isinstance(result, dict) else []

        # 승인 게이트 -----------------------------------------------------
        approval_mode = (event.approval or {}).get("mode") or approval_default
        pending = _interrupt_list(result)
        approval_log: dict[str, Any] = {"requested": False}
        if pending:
            payload = getattr(pending[0], "value", pending[0])
            approval_log = {
                "requested": True,
                "payload": payload,
                "mode": approval_mode,
                "reason": (event.approval or {}).get("reason", ""),
            }
            decision = {"type": "approve" if approval_mode == "approve" else "reject"}
            if approval_mode != "approve":
                decision["message"] = (
                    (event.approval or {}).get("reason")
                    or "지금은 보내지 않는다. 초안만 남겨 둔다."
                )
            result = _resume(agent, decision, thread)
            messages = list(result.get("messages", [])) if isinstance(result, dict) else []
            approval_log["decision"] = decision
            approval_log["outbox_after"] = len(session.outbox)
            if decision["type"] == "reject":
                for notice_id in targets:
                    verdict = session.verdicts.get(notice_id)
                    if verdict:
                        ledger.append(
                            notice_id=notice_id,
                            canonical_key=verdict.canonical_key,
                            content_hash=verdict.content_hash,
                            status="APPLY_REJECTED",
                            reason_code="ACT",
                            summary="승인 거절 — 발송하지 않음",
                            event_id=event.event_id,
                        )
        (folder / "approval.json").write_text(
            json.dumps(approval_log, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # 대화 기록 -------------------------------------------------------
        transcript = {
            "event": event.event_id,
            "messages": [_msg_to_dict(m) for m in messages],
        }
        (folder / "transcript.json").write_text(
            json.dumps(transcript, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )

        # 정합성 검사 -----------------------------------------------------
        checks: list[dict[str, Any]] = []
        for notice_id in targets:
            exp = expected[notice_id]
            actual = session.decisions.get(notice_id)
            auto = actual is None
            if auto:  # 에이전트가 기록을 빠뜨리면 러너가 사실만 남긴다
                actual = ledger.record_verdict(exp, event.event_id)
                actual["auto"] = True
            checks.append(
                {
                    "notice_id": notice_id,
                    "expected": f"{exp.action}/{exp.reason_code}",
                    "recorded": f"{actual['status']}/{actual['reason_code']}" + (" (자동)" if auto else ""),
                    "match": actual["reason_code"] == exp.reason_code,
                    "auto": auto,
                }
            )
        (folder / "verify.json").write_text(
            json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        record.update(
            {
                "verdicts": {k: v.to_dict() for k, v in expected.items()},
                "recorded": {k: v for k, v in session.decisions.items() if k in targets},
                "approval": approval_log,
                "verify": checks,
                "cards": {k: v for k, v in session.cards.items() if k in targets},
                "cards_written": [
                    c["path"] for c in session.cards_log if c["event_id"] == event.event_id
                ],
                "elapsed_sec": round((datetime.now() - started).total_seconds(), 1),
                "tool_calls": len([c for c in session.tool_calls if c["event_id"] == event.event_id]),
            }
        )
        records.append(record)
        verdict_line = " / ".join(f"{k}:{v.action}/{v.reason_code}" for k, v in expected.items())
        print(f"  [{event.event_id}] {verdict_line} ({record['elapsed_sec']}s, 도구 {record['tool_calls']}회)", flush=True)

    # 결과 저장 -----------------------------------------------------------
    summary = {
        "run_id": run_id,
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "profile": str(profile_path),
        "goal": profile.goal,
        "dry_run": dry_run,
        "model": "dry-run" if dry_run else (model or DEFAULT_MODEL),
        "events": records,
        "tool_calls": session.tool_calls,
        "outbox": session.outbox,
    }
    (run_dir / "trace.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    (run_dir / "SUMMARY.md").write_text(render_summary(summary, notices), encoding="utf-8")
    return run_dir


def _resume(agent: Any, decision: dict[str, Any], thread: dict[str, Any]) -> Any:
    from langgraph.types import Command

    return agent.invoke(Command(resume={"decisions": [decision]}), thread)


def render_summary(summary: dict[str, Any], notices: dict[str, Notice]) -> str:
    lines = [
        f"# 실행 요약 — {summary['run_id']}",
        "",
        f"- 목표(goal): `{summary['goal']}` · 모델: `{summary['model']}` · 이벤트 {len(summary['events'])}건",
        "",
        "| # | 이벤트 | 공고 | 판정 | 사유 | 기록 일치 |",
        "|---|---|---|---|---|---|",
    ]
    spoken = silent = 0
    for i, rec in enumerate(summary["events"], start=1):
        for notice_id, verdict in rec.get("verdicts", {}).items():
            title = notices[notice_id].title if notice_id in notices else notice_id
            match = ""
            for check in rec.get("verify", []):
                if check["notice_id"] == notice_id:
                    match = "○" if check["match"] else "✗"
            if verdict["action"] == "SILENT":
                silent += 1
            else:
                spoken += 1
            lines.append(
                f"| {i} | {rec['event_id']} | {title} | {verdict['action']} | "
                f"{verdict['reason_code']} | {match} |"
            )
    lines += [
        "",
        f"**말을 건 건 {spoken}건 / 조용히 넘긴 건 {silent}건.**",
        "",
        "## 침묵 사유",
    ]
    for rec in summary["events"]:
        for notice_id, verdict in rec.get("verdicts", {}).items():
            if verdict["action"] == "SILENT":
                lines.append(f"- `{notice_id}` {verdict['reason_code']} — {verdict['summary']}")
    if summary.get("outbox"):
        lines.append("")
        lines.append("## 승인 후 발송(outbox)")
        for env in summary["outbox"]:
            lines.append(f"- {env['notice_id']} → {env['channel']} ({env['recipient']})")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="문지기 — 이벤트 재생 실행기")
    parser.add_argument("--data", default=str(DATA_DIR))
    parser.add_argument("--events", default=str(EVENTS_DIR))
    parser.add_argument("--out", default=str(RUNS_DIR))
    parser.add_argument("--profile", default="")
    parser.add_argument("--approval", default="none", choices=["none", "approve", "reject"])
    parser.add_argument("--dry-run", action="store_true", help="LLM 없이 판문만 실행")
    parser.add_argument("--model", default=None)
    parser.add_argument("--tag", default="")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--only", default="", help="이벤트 ID만 골라 실행 (예: E01,E02)")
    args = parser.parse_args(argv)

    data_dir = Path(args.data).resolve()
    profile_path = Path(args.profile).resolve() if args.profile else data_dir / "profile.json"
    run_dir = run(
        data_dir=data_dir,
        events_dir=Path(args.events).resolve(),
        out_root=Path(args.out).resolve(),
        profile_path=profile_path,
        approval_default=args.approval,
        dry_run=args.dry_run,
        model=args.model,
        tag=args.tag,
        run_id=args.run_id,
        only=[e for e in args.only.split(",") if e],
    )

    print(f"실행 완료: {run_dir}")
    print((run_dir / "SUMMARY.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
