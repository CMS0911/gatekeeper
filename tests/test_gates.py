"""판문 회귀 테스트 — 판정이 조용히 바뀌지 않게 고정한다."""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path

import pytest

os.environ.setdefault("GATEKEEPER_TODAY", "2026-12-18")

from gatekeeper.config import KST, Paths  # noqa: E402
from gatekeeper.gates import rank_batch, run_gates  # noqa: E402
from gatekeeper.models import Event, Notice  # noqa: E402
from gatekeeper.store import Ledger, load_calendar, load_notices, load_profile  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TODAY = date(2026, 12, 18)
NOW = datetime(2026, 12, 18, 10, 0, tzinfo=KST)


@pytest.fixture()
def env(tmp_path: Path):
    profile = load_profile(DATA / "profile.json")
    startup = load_profile(DATA / "profile_startup.json")
    notices = load_notices(DATA / "notices")
    calendar = load_calendar(DATA / "calendar.json")
    ledger = Ledger.from_seed(DATA / "ledger.seed.jsonl", tmp_path / "ledger.jsonl", "test")
    return profile, startup, notices, calendar, ledger


def decide(notice: Notice, profile, ledger, calendar, batch_policy=None):
    return run_gates(
        notice,
        profile=profile,
        ledger=ledger,
        calendar=calendar,
        today=TODAY,
        now=NOW,
        event_id="test",
        batch_policy=batch_policy,
    )


def test_out_of_scope_for_other_goal(env):
    profile, _, notices, calendar, ledger = env
    verdict = decide(notices["N01"], profile, ledger, calendar)
    assert (verdict.action, verdict.reason_code) == ("SILENT", "OUT_OF_SCOPE")


def test_same_notice_acts_under_startup_goal(env):
    _, startup, notices, calendar, ledger = env
    verdict = decide(notices["N01"], startup, ledger, calendar)
    assert (verdict.action, verdict.reason_code) == ("ACT", "ACT")


def test_expired(env):
    profile, _, notices, calendar, ledger = env
    verdict = decide(notices["N04"], profile, ledger, calendar)
    assert verdict.reason_code == "EXPIRED"


def test_ineligible_age(env):
    profile, _, notices, calendar, ledger = env
    verdict = decide(notices["N05"], profile, ledger, calendar)
    assert verdict.reason_code == "INELIGIBLE"
    assert "만 34세 이하" in " ".join(verdict.gates[-1].evidence)


def test_too_late_uses_calendar(env):
    profile, _, notices, calendar, ledger = env
    verdict = decide(notices["N02"], profile, ledger, calendar)
    assert verdict.reason_code == "TOO_LATE"
    assert verdict.metrics["usable_days"] < verdict.metrics["required_prep_days"]


def test_duplicate_after_first_sighting(env):
    profile, _, notices, calendar, ledger = env
    first = decide(notices["N02"], profile, ledger, calendar)
    ledger.record_verdict(first, "E02")
    second = decide(notices["N02"], profile, ledger, calendar)
    assert second.reason_code == "DUPLICATE"


def test_already_handled_from_seed(env):
    profile, _, notices, calendar, ledger = env
    verdict = decide(notices["N03"], profile, ledger, calendar)
    assert verdict.reason_code == "ALREADY_HANDLED"


def test_updated_notice_reaches_act_with_delta(env):
    profile, _, notices, calendar, ledger = env
    verdict = decide(notices["N06"], profile, ledger, calendar)
    assert verdict.reason_code == "ACT"
    fields = {row["field"] for row in verdict.delta}
    assert {"마감", "제출서류"} <= fields


def test_batch_cap_keeps_three(env):
    profile, _, notices, calendar, ledger = env
    ids = ["N11", "N12", "N13", "N16", "N17"]
    allowed = rank_batch(
        [notices[i] for i in ids],
        profile=profile,
        ledger=ledger,
        calendar=calendar,
        today=TODAY,
        now=NOW,
        cap=3,
    )
    assert len(allowed) == 3
    policy = {"batch_id": "b1", "cap": 3, "allowed": allowed}
    verdicts = {i: decide(notices[i], profile, ledger, calendar, policy) for i in ids}
    capped = [i for i, v in verdicts.items() if v.reason_code == "DAILY_CAP"]
    assert len(capped) == 2


def test_gate_messages_never_claim_unknown_facts(env):
    """확인 안 된 조항은 '확인 필요'로 남고, 판정을 불통과로 만들지 않는다."""
    profile, _, notices, calendar, ledger = env
    verdict = decide(notices["N07"], profile, ledger, calendar)
    assert verdict.reason_code == "ACT"
    assert verdict.needs_check
