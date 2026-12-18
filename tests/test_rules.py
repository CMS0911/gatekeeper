"""규칙 단위 테스트 — 준비 소요일·일정 용량·자격 대조."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from gatekeeper.config import KST
from gatekeeper.models import Eligibility, Notice, Profile
from gatekeeper.rules import available_days, base_prep_days, check_eligibility, doc_weight

ROOT = Path(__file__).resolve().parents[1]


def make_notice(**kwargs) -> Notice:
    base = dict(
        notice_id="T1",
        title="테스트 공고",
        organization="테스트 기관",
        url="https://example.org",
        canonical_key="test:1",
        category="employment",
        deadline=datetime(2026, 12, 30, 18, 0, tzinfo=KST),
        collected_at="2026-12-18",
        source_type="synthetic_sample",
        eligibility=Eligibility(),
        requirements=["응시원서", "이력서"],
    )
    base.update(kwargs)
    return Notice(**base)


def make_profile(**kwargs) -> Profile:
    base = dict(
        name="테스트",
        birth_date=date(1988, 9, 11),
        region="서울 송파구",
        career_summary="행정 7년",
        career_years=7.8,
        business_registered=False,
        employment_status="미취업자",
        team_size=1,
        goal="employment",
        preferences={"daily_capacity_hours": 2.0},
    )
    base.update(kwargs)
    return Profile(**base)


def test_doc_weights():
    assert doc_weight("직무수행계획서") == 2.0
    assert doc_weight("개인정보 제공 동의서") == 0.0
    assert doc_weight("졸업증명서") == 1.0
    assert doc_weight("이력서") == 0.5


def test_prep_days_scales_with_documents():
    small = make_notice(requirements=["응시원서", "이력서"])
    big = make_notice(requirements=["응시원서", "이력서", "자기소개서", "직무수행계획서", "경력증명서"])
    assert base_prep_days(small)[0] < base_prep_days(big)[0]
    assert base_prep_days(big)[0] == 5


def test_capacity_excludes_busy_days():
    calendar = {
        "busy": [{"date": "2026-12-19", "start": "09:00", "end": "21:00", "title": "종일 행사"}]
    }
    cap = available_days(calendar, date(2026, 12, 18), date(2026, 12, 22), datetime(2026, 12, 18, 10, 0, tzinfo=KST), 2.0)
    assert "2026-12-19" not in cap["usable_days"]
    assert "2026-12-18" in cap["usable_days"]


def test_eligibility_age_and_business():
    profile = make_profile()
    notice = make_notice(eligibility=Eligibility(age_max=34, clauses=["만 34세 이하"]))
    ok, failures, _, _ = check_eligibility(notice, profile, date(2026, 12, 18))
    assert not ok and any("연령 초과" in f for f in failures)

    notice2 = make_notice(eligibility=Eligibility(business_registered_required=True))
    ok2, failures2, _, _ = check_eligibility(notice2, profile, date(2026, 12, 18))
    assert not ok2 and any("사업자등록" in f for f in failures2)


def test_eligibility_passes_when_prebusiness():
    profile = make_profile()
    notice = make_notice(eligibility=Eligibility(business_registered_required=False, region=["서울"]))
    ok, failures, _, _ = check_eligibility(notice, profile, date(2026, 12, 18))
    assert ok, failures
