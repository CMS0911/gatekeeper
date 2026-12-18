"""도구 가드레일 테스트 — 판정을 우회하거나 소음을 만들 수 없어야 한다."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from gatekeeper.config import KST, Paths
from gatekeeper.models import Event
from gatekeeper.store import Ledger, load_calendar, load_notices, load_profile
from gatekeeper.tools import Session, build_tools

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


@pytest.fixture()
def session(tmp_path: Path) -> Session:
    paths = Paths.build(DATA, tmp_path / "run")
    paths.ensure()
    ledger = Ledger.from_seed(DATA / "ledger.seed.jsonl", paths.run_dir / "ledger.jsonl", "test")
    return Session(
        run_id="test",
        paths=paths,
        profile=load_profile(DATA / "profile.json"),
        notices=load_notices(DATA / "notices"),
        ledger=ledger,
        calendar=load_calendar(DATA / "calendar.json"),
        today=date(2026, 12, 18),
        now=datetime(2026, 12, 18, 10, 0, tzinfo=KST),
        event=Event(event_id="T1", type="notice_arrived", notice_id="N01", requested_action="apply"),
    )


def tools_of(session: Session) -> dict:
    return {t.name: t for t in build_tools(session)}


def test_write_card_refused_without_gate(session):
    tools = tools_of(session)
    result = tools["write_card"].invoke({"notice_id": "N01", "kind": "판단카드", "content": "x"})
    assert result.startswith("거부")


def test_write_card_refused_for_silent(session):
    tools = tools_of(session)
    tools["run_gate"].invoke({"notice_id": "N01"})  # employment 목표 → OUT_OF_SCOPE
    result = tools["write_card"].invoke({"notice_id": "N01", "kind": "판단카드", "content": "x"})
    assert "SILENT" in result
    assert not list((session.paths.cards_dir).glob("*.md"))


def test_write_decision_refuses_mismatch(session):
    tools = tools_of(session)
    tools["run_gate"].invoke({"notice_id": "N01"})
    result = tools["write_decision"].invoke(
        {"notice_id": "N01", "action": "ACT", "reason_code": "ACT", "note": "일부러 다르게"}
    )
    assert result.startswith("거부")
    assert session.decisions == {}


def test_apply_card_requires_extraction(session):
    tools = tools_of(session)
    tools["run_gate"].invoke({"notice_id": "N07"})  # ACT + apply 요청
    refused = tools["write_card"].invoke({"notice_id": "N07", "kind": "판단카드", "content": "x"})
    assert "요건심사관" in refused
    tools["submit_extraction"].invoke({"notice_id": "N07", "table": "| 조항 | 판정 |"})
    ok = tools["write_card"].invoke({"notice_id": "N07", "kind": "판단카드", "content": "본문"})
    assert ok.startswith("저장했다")


def test_send_application_requires_decision_then_draft(session):
    tools = tools_of(session)
    tools["run_gate"].invoke({"notice_id": "N07"})
    tools["submit_extraction"].invoke({"notice_id": "N07", "table": "표"})

    # 1) 판단 기록 없이 보내려 하면 거부 — 외부 행동 전에 원장이 있어야 한다
    blocked = tools["send_application"].invoke(
        {"notice_id": "N07", "channel": "portal", "recipient": "서울시"}
    )
    assert "판단 기록" in blocked
    assert not (session.paths.outbox_dir / "N07.json").exists()

    # 2) 판단 기록은 있고 초안이 없으면 또 거부
    tools["write_decision"].invoke(
        {"notice_id": "N07", "action": "ACT", "reason_code": "ACT", "note": "판단 완료"}
    )
    no_draft = tools["send_application"].invoke(
        {"notice_id": "N07", "channel": "portal", "recipient": "서울시"}
    )
    assert "지원초안" in no_draft
    assert not (session.paths.outbox_dir / "N07.json").exists()
