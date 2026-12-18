"""예제 데이터 생성기 — 공고 17건 · 프로필 2종 · 일정 · 원장 시드.

공고는 두 종류다.
  public_notice    : 공개 공고에서 제목·기관·마감·접수 채널을 확인해 요약한 것(출처 URL·수집일 기재)
  synthetic_sample : 판문(중복·자격·여유·정합)을 검증하기 위해 만든 표본. 제목에 [샘플] 표기

공고문 전문을 재배포하지 않는다. 원문 확인이 필요한 항목은 verification_needed에 남긴다.
실행: python tools/build_dataset.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
NOTICES = DATA / "notices"
COLLECTED = "2026-12-18"

# 공고 표 ---------------------------------------------------------------
# (id, title, org, url, canonical_key, category, deadline, source_type, eligibility, requirements,
#  requirements_verified, body_excerpt, contact, version, revision_note)
NOTICE_ROWS = [
    dict(
        notice_id="N01",
        title="[샘플] 2027 송파구 청년 창업스쿨 1기 참여자 모집",
        organization="송파구청 일자리정책과",
        url="https://www.songpa.go.kr/ (샘플 — 실제 공고 아님)",
        canonical_key="songpa:2027-youth-startup-school",
        category="startup_funding",
        deadline="2026-12-30T18:00:00+09:00",
        source_type="synthetic_sample",
        eligibility={
            "business_registered_required": False,
            "region": ["서울", "송파"],
            "age_max": 39,
            "clauses": ["서울시 거주 만 39세 이하 예비창업자", "사업자등록 없는 자"],
        },
        requirements=["참가신청서", "사업계획서"],
        requirements_verified=True,
        body_excerpt="창업 교육 8주 + 멘토링. 예비창업자 대상, 사업자등록 보유자는 신청 불가.",
        contact="02-2147-2000",
    ),
    dict(
        notice_id="N02",
        title="2026년도 국회기록원 전문임기제공무원 다급(AI) 경력경쟁채용시험 공고",
        organization="국회 국회기록원",
        url="https://www.gojobs.go.kr/apmView.do?empmnsn=401704",
        canonical_key="assembly:2026-records-ai-da",
        category="employment",
        deadline="2026-12-21T18:00:00+09:00",
        source_type="public_notice",
        eligibility={
            "verification_needed": [
                "경력·학위 요건 원문 확인(공고문 자격요건 '자격증, 경력, 학위 등')",
                "제출서류 목록 원문 확인(목록 자료에 없음)",
            ],
        },
        requirements=["응시원서", "이력서", "자기소개서", "경력증명서"],
        requirements_verified=False,
        body_excerpt=(
            "모집분야 일반행정업무 / 선발직급 전문임기제 다급 / 근무지 서울 영등포구. "
            "접수 2026-12-07~12-21, 온라인 접수(gosi.assembly.go.kr). 자격요건은 공고문 참조."
        ),
        contact="02-6788-3434",
    ),
    dict(
        notice_id="N03",
        title="[샘플] 2027 청년 일경험(체험형 인턴) 지원사업",
        organization="고용노동부 서울지방고용노동청",
        url="https://www.work24.go.kr/ (샘플 — 실제 공고 아님)",
        canonical_key="moel:2027-youth-experience",
        category="employment",
        deadline="2026-12-31T18:00:00+09:00",
        source_type="synthetic_sample",
        eligibility={"age_max": 34, "employment_status": ["미취업자"], "clauses": ["만 34세 이하 미취업 청년"]},
        requirements=["참여신청서", "자기소개서", "주민등록초본"],
        requirements_verified=True,
        body_excerpt="체험형 인턴 3개월. 이미 신청 완료한 건으로 원장에 기록되어 있다.",
        contact="02-2004-7000",
    ),
    dict(
        notice_id="N04",
        title="서울특별시 성북구의회 시간선택제임기제공무원 마급(일반행정) 채용 공고",
        organization="서울특별시 성북구의회 의회사무국",
        url="https://gongjunmojob.com/jd/f2261606-dd5a-4212-bf2a-39f80b019dc3",
        canonical_key="seongbuk:2026-council-admin",
        category="employment",
        deadline="2026-12-14T23:59:00+09:00",
        source_type="public_notice",
        eligibility={"clauses": ["경력 무관", "학력 고졸~대졸"], "region": ["서울"]},
        requirements=["응시원서", "이력서", "자기소개서"],
        requirements_verified=True,
        body_excerpt=(
            "접수 2026-12-10~12-14. 채용분야 일반행정, 시간선택제임기제 마급 1명, 계약기간 1년. "
            "문의 성북구의회 의회사무국."
        ),
        contact="02-2241-5853",
    ),
    dict(
        notice_id="N05",
        title="[샘플] 2027 청년창업사관학교(서울) 입교생 모집",
        organization="중소벤처기업진흥공단 서울지역본부",
        url="https://www.kosmes.or.kr/ (샘플 — 실제 공고 아님)",
        canonical_key="kosmes:2027-youth-academy",
        category="startup_funding",
        deadline="2026-12-31T18:00:00+09:00",
        source_type="synthetic_sample",
        eligibility={
            "age_max": 34,
            "business_registered_required": False,
            "clauses": ["만 34세 이하 예비창업자", "사업자등록 3년 미만"],
        },
        requirements=["입교신청서", "사업계획서", "대표자 이력서"],
        requirements_verified=True,
        body_excerpt="청년 예비창업자 대상 사무공간·사업화 자금 지원. 만 34세 이하만 신청 가능.",
        contact="02-769-6000",
    ),
    dict(
        notice_id="N06",
        title="[샘플] 2027 마포구 청년 디지털 일자리 사업 참여자 모집",
        organization="마포구청 일자리경제과",
        url="https://www.mapo.go.kr/ (샘플 — 실제 공고 아님)",
        canonical_key="mapo:2027-youth-digital-jobs",
        category="employment",
        deadline="2026-12-31T18:00:00+09:00",
        source_type="synthetic_sample",
        eligibility={"age_min": 19, "age_max": 39, "employment_status": ["미취업자"]},
        requirements=["참여신청서", "이력서", "포트폴리오"],
        requirements_verified=True,
        body_excerpt=(
            "디지털 직무 6개월 계약직. 마감이 2026-12-19에서 12-31로 연장되고 제출서류가 "
            "4종에서 3종으로 줄었다(변경 공고)."
        ),
        contact="02-3153-8000",
        version=2,
        revision_note="마감 연장(12-19 → 12-31) 및 제출서류 축소(4종 → 3종)",
    ),
    dict(
        notice_id="N07",
        title="2026년 제12회 서울특별시 임기제공무원 경력경쟁임용시험 공고",
        organization="서울특별시 인재채용과",
        url="https://www.seoul.go.kr/news/news_employ.do?bbsNo=166&curPage=1&selmenu=M000",
        canonical_key="seoul:2026-12th-fixed-term",
        category="employment",
        deadline="2026-12-28T18:00:00+09:00",
        source_type="public_notice",
        eligibility={
            "region": None,
            "verification_needed": [
                "선발 직무분야별 응시자격(경력·학위) 원문 확인",
                "응시원서 접수 기간·방법 원문 확인(목록은 마감일만 표시)",
            ],
            "clauses": ["등록일 2026-12-18, 채용마감일 2026-12-28"],
        },
        requirements=[
            "응시원서",
            "이력서",
            "자기소개서",
            "직무수행계획서",
            "개인정보 제공 동의서",
            "자격요건 검증 동의서",
            "주민등록초본",
            "졸업증명서",
            "경력증명서",
        ],
        requirements_verified=False,
        body_excerpt=(
            "서울시 임기제공무원 경력경쟁임용. 제11회 공고문 기준 제출서류는 응시원서·이력서·"
            "자기소개서·직무수행계획서·동의서 2종·주민등록초본·졸업증명서·경력증명서 9종이며, "
            "응시수수료(서울시 수입증지)를 원서에 붙인다. 제12회 서식은 원문 확인 필요."
        ),
        contact="02-3488-2343",
    ),
    dict(
        notice_id="N08",
        title="국회예산정책처 임기제공무원 채용공고(분석관 2직위)",
        organization="국회 국회예산정책처",
        url="https://gongwork.com/kind/%EC%9E%84%EA%B8%B0%EC%A0%9C/%EC%84%9C%EC%9A%B8/",
        canonical_key="nabo:2026-analyst",
        category="employment",
        deadline="2026-12-29T18:00:00+09:00",
        source_type="public_notice",
        eligibility={
            "verification_needed": ["분석관 응시자격(전공·경력) 원문 확인", "제출서류 원문 확인"],
        },
        requirements=["응시원서", "이력서", "자기소개서", "직무수행계획서", "경력증명서"],
        requirements_verified=False,
        body_excerpt="국회예산정책처 임기제공무원(분석관 2직위). 마감 2026-12-29. 접수 방법 원문 확인 필요.",
        contact="",
    ),
    dict(
        notice_id="N09",
        title="서울특별시 강동구 일반임기제공무원 채용 공고(홍보영상제작·임기제지방행정서기)",
        organization="서울특별시 강동구",
        url="https://gongwork.com/kind/%EC%9E%84%EA%B8%B0%EC%A0%9C/%EC%84%9C%EC%9A%B8/",
        canonical_key="gangdong:2026-pr-video",
        category="employment",
        deadline="2026-12-21T18:00:00+09:00",
        source_type="public_notice",
        eligibility={"verification_needed": ["영상 제작 경력 요건 원문 확인"]},
        requirements=["응시원서", "이력서", "자기소개서", "직무수행계획서"],
        requirements_verified=False,
        body_excerpt="강동구 일반임기제 1명. 홍보영상제작 및 임기제지방행정서기. 마감 2026-12-21.",
        contact="",
    ),
    dict(
        notice_id="N10",
        title="서울특별시 마포구 시간선택제임기제공무원 마급(CCTV 통합관제센터 관제요원) 신규채용",
        organization="서울특별시 마포구",
        url="https://gongwork.com/kind/%EC%9E%84%EA%B8%B0%EC%A0%9C/%EC%84%9C%EC%9A%B8/",
        canonical_key="mapo:2026-cctv-operator",
        category="employment",
        deadline="2026-12-21T18:00:00+09:00",
        source_type="public_notice",
        eligibility={"verification_needed": ["교대근무 가능 여부·자격요건 원문 확인"]},
        requirements=["응시원서", "이력서", "자기소개서"],
        requirements_verified=False,
        body_excerpt="마포구 CCTV 통합관제센터 관제요원 5명. 시간선택제임기제 마급. 마감 2026-12-21.",
        contact="",
    ),
    dict(
        notice_id="N11",
        title="서대문구 시간선택제임기제공무원(라급, 청년공간 운영) 채용시험계획 공고",
        organization="서울특별시 서대문구 교육문화체육국",
        url="https://gongwork.com/kind/%EC%9E%84%EA%B8%B0%EC%A0%9C/%EC%84%9C%EC%9A%B8/",
        canonical_key="seodaemun:2026-youth-space",
        category="employment",
        deadline="2026-12-30T18:00:00+09:00",
        source_type="public_notice",
        eligibility={"verification_needed": ["청년공간 운영 경력 요건 원문 확인"]},
        requirements=["응시원서", "이력서", "자기소개서", "경력증명서"],
        requirements_verified=False,
        body_excerpt="서대문구 청년공간 운영 시간선택제임기제 라급 1명. 마감 2026-12-30.",
        contact="",
    ),
    dict(
        notice_id="N12",
        title="[외교부 공고 제2026-191호] 외교부 통역 전문인력(전문임기제 나급) 경력경쟁채용시험 공고",
        organization="외교부",
        url="https://gongwork.com/kind/%EC%9E%84%EA%B8%B0%EC%A0%9C/%EC%84%9C%EC%9A%B8/",
        canonical_key="mofa:2026-interpreter",
        category="employment",
        deadline="2026-12-29T18:00:00+09:00",
        source_type="public_notice",
        eligibility={"verification_needed": ["통역 언어·경력 요건 원문 확인"]},
        requirements=["응시원서", "이력서", "자기소개서", "경력증명서", "어학성적 증명서"],
        requirements_verified=False,
        body_excerpt="외교부 통역 전문인력 7명. 전문임기제 나급. 마감 2026-12-29.",
        contact="",
    ),
    dict(
        notice_id="N13",
        title="국가인권위원회 임기제공무원(군인권, 운전) 경력경쟁채용시험 공고",
        organization="국가인권위원회",
        url="https://gongwork.com/kind/%EC%9E%84%EA%B8%B0%EC%A0%9C/%EC%84%9C%EC%9A%B8/",
        canonical_key="nhrck:2026-fixed-term",
        category="employment",
        deadline="2026-12-28T18:00:00+09:00",
        source_type="public_notice",
        eligibility={"verification_needed": ["군인권 분야 전공·경력 요건 원문 확인"]},
        requirements=["응시원서", "이력서", "자기소개서", "경력증명서"],
        requirements_verified=False,
        body_excerpt="국가인권위원회 임기제 2명(군인권, 운전). 마감 2026-12-28.",
        contact="",
    ),
    dict(
        notice_id="N14",
        title="2026년 제11회 서울특별시 임기제공무원 경력경쟁임용시험 공고",
        organization="서울특별시 인재채용과",
        url="https://www.seoul.go.kr/news/news_employ.do?nttNo=470209",
        canonical_key="seoul:2026-11th-fixed-term",
        category="employment",
        deadline="2026-11-23T18:00:00+09:00",
        source_type="public_notice",
        eligibility={
            "clauses": [
                "지역·연령·성별: 제한 없음 (단, 남자의 경우 병역을 필하였거나 면제된 자)",
                "접수기간 2026-11-19 ~ 2026-11-23",
            ]
        },
        requirements=["응시원서", "이력서", "자기소개서", "직무수행계획서", "주민등록초본", "졸업증명서", "경력증명서"],
        requirements_verified=True,
        body_excerpt=(
            "공고 게시판의 채용마감일자는 2026-12-30으로 표시되지만 실제 응시원서 접수는 "
            "2026-11-19~11-23에 끝났다. 목록의 마감일만 보고 판단하면 안 되는 사례."
        ),
        contact="02-3488-2343",
    ),
    dict(
        notice_id="N15",
        title="2026년 예비창업패키지 예비창업자 모집(2차 수정공고)",
        organization="중소벤처기업부·창업진흥원",
        url="https://www.bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_000000000119019",
        canonical_key="kstartup:2026-preliminary-package",
        category="startup_funding",
        deadline="2026-03-26T16:00:00+09:00",
        source_type="public_notice",
        eligibility={
            "business_registered_required": False,
            "clauses": [
                "신청자 명의의 사업자등록증을 보유하고 있지 않은 자(기준일 2026-01-22)",
                "법인의 법률상 대표권을 가지고 있지 않은 자",
            ],
        },
        requirements=["사업계획서", "증빙서류"],
        requirements_verified=True,
        body_excerpt=(
            "중소벤처기업부 공고 제2026-207호. 접수 2026-03-06~03-26 18:00, K-Startup 온라인 신청. "
            "사업화 자금 평균 0.4억원. 2026년 회차는 종료."
        ),
        contact="1357",
    ),
    dict(
        notice_id="N16",
        title="[샘플] 2027 공공데이터·AI 활용 아이디어 공모전",
        organization="한국지능정보사회진흥원(NIA)",
        url="https://www.nia.or.kr/ (샘플 — 실제 공고 아님)",
        canonical_key="nia:2027-public-data-ai-idea",
        category="competition",
        deadline="2027-01-08T18:00:00+09:00",
        source_type="synthetic_sample",
        eligibility={"team_size_max": 5, "clauses": ["개인 또는 5인 이하 팀"]},
        requirements=["참가신청서", "아이디어 기획서", "포트폴리오"],
        requirements_verified=True,
        body_excerpt="공공데이터와 생성형 AI를 결합한 서비스 아이디어 공모. 시상금 별도.",
        contact="",
    ),
    dict(
        notice_id="N17",
        title="[샘플] 2027 상반기 서울 청년 구직활동 지원사업",
        organization="서울특별시 일자리정책과",
        url="https://www.seoul.go.kr/ (샘플 — 실제 공고 아님)",
        canonical_key="seoul:2027-youth-job-search",
        category="employment",
        deadline="2026-12-31T18:00:00+09:00",
        source_type="synthetic_sample",
        eligibility={"age_min": 19, "age_max": 39, "employment_status": ["미취업자"]},
        requirements=["참여신청서", "자기소개서"],
        requirements_verified=True,
        body_excerpt="미취업 청년 구직활동비 월 50만원, 6개월. 월 1회 구직활동 인증 필요.",
        contact="",
    ),
]

PROFILE = {
    "name": "최민서",
    "birth_date": "1988-09-11",
    "region": "서울 송파구",
    "career_summary": "지방행정 7년 10개월, 생성형 AI 프로덕트 기획·바이브코딩 병행",
    "career_years": 7.83,
    "business_registered": False,
    "employment_status": "미취업자",
    "team_size": 1,
    "goal": "employment",
    "preferences": {
        "min_prep_days": 2,
        "max_items_per_day": 3,
        "daily_capacity_hours": 2.0,
        "category_priority": ["employment", "competition", "training", "startup_funding"],
        "note": "개인화 스위치는 goal 하나다. goal을 startup_funding으로 바꾸면 같은 공고가 다르게 판정된다.",
    },
}

CALENDAR = {
    "timezone": "Asia/Seoul",
    "note": "예제용 고정 일정. 실제 캘린더 연동으로 교체할 수 있다.",
    "busy": [
        {"date": "2026-12-18", "start": "20:00", "end": "22:00", "title": "AI 스킬업 캠프 5회차"},
        {"date": "2026-12-19", "start": "09:00", "end": "21:00", "title": "얍커톤 29기 (성수)"},
        {"date": "2026-12-20", "start": "13:00", "end": "16:00", "title": "뉴니콘스 특강"},
        {"date": "2026-12-22", "start": "00:00", "end": "02:00", "title": "Dark Factory 제출 마감"},
    ],
}

LEDGER_SEED = [
    {
        "ts": "2026-12-15T10:22:00+09:00",
        "run_id": "seed",
        "event_id": "seed",
        "notice_id": "N03",
        "canonical_key": "moel:2027-youth-experience",
        "content_hash": "seed-N03",
        "status": "APPLIED",
        "reason_code": "ACT",
        "summary": "데모 시드 — 2027 청년 일경험 지원사업에 이미 지원 완료",
        "deadline": "2026-12-31T18:00:00+09:00",
        "requirements": ["참여신청서", "자기소개서", "주민등록초본"],
    },
    {
        "ts": "2026-12-17T21:40:00+09:00",
        "run_id": "seed",
        "event_id": "seed",
        "notice_id": "N06",
        "canonical_key": "mapo:2027-youth-digital-jobs",
        "content_hash": "seed-N06-v1",
        "status": "SILENT",
        "reason_code": "TOO_LATE",
        "summary": "데모 시드 — 마감 D-2, 서류 4종이라 이번 회차는 넘김",
        "deadline": "2026-12-19T18:00:00+09:00",
        "requirements": ["참여신청서", "이력서", "사업계획서", "포트폴리오"],
    },
]


def main() -> None:
    NOTICES.mkdir(parents=True, exist_ok=True)
    for row in NOTICE_ROWS:
        payload = {
            "notice_id": row["notice_id"],
            "title": row["title"],
            "organization": row["organization"],
            "url": row["url"],
            "canonical_key": row["canonical_key"],
            "category": row["category"],
            "deadline": row["deadline"],
            "collected_at": COLLECTED,
            "source_type": row["source_type"],
            "eligibility": row.get("eligibility", {}),
            "requirements": row.get("requirements", []),
            "requirements_verified": row.get("requirements_verified", True),
            "body_excerpt": row.get("body_excerpt", ""),
            "raw_text": row.get("body_excerpt", ""),
            "contact": row.get("contact", ""),
            "version": row.get("version", 1),
            "revision_note": row.get("revision_note", ""),
        }
        (NOTICES / f"{row['notice_id']}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    (DATA / "profile.json").write_text(json.dumps(PROFILE, ensure_ascii=False, indent=2), encoding="utf-8")
    startup = dict(PROFILE)
    startup["goal"] = "startup_funding"
    startup["preferences"] = dict(PROFILE["preferences"])
    startup["preferences"]["category_priority"] = ["startup_funding", "competition", "training", "employment"]
    startup["preferences"]["note"] = "개인화 A/B — goal만 startup_funding으로 바꾼 사본"
    (DATA / "profile_startup.json").write_text(
        json.dumps(startup, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA / "calendar.json").write_text(json.dumps(CALENDAR, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "ledger.seed.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in LEDGER_SEED) + "\n", encoding="utf-8"
    )
    print(f"공고 {len(NOTICE_ROWS)}건, 프로필 2종, 일정, 원장 시드 {len(LEDGER_SEED)}건 생성 완료")


if __name__ == "__main__":
    main()
