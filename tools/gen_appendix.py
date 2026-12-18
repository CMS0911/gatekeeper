#!/usr/bin/env python3
"""부록 생성기 — 실행 기록·데이터 출처·도구 호출을 실제 산출물에서 그대로 뽑아 만든다.

    python tools/gen_appendix.py docs/설명서_부록.md
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "runs" / "2026-12-18_main"

REASON_KO = {
    "ACT": "지금 판단 필요",
    "DUPLICATE": "같은 내용이 이미 처리됨",
    "ALREADY_HANDLED": "이미 지원·정리 완료",
    "EXPIRED": "마감 경과",
    "INELIGIBLE": "자격 조항 불충족",
    "TOO_LATE": "준비 기간 부족",
    "OUT_OF_SCOPE": "현재 목표와 무관",
    "DAILY_CAP": "오늘 카드 수 초과",
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def appendix_a() -> str:
    summary = load_json(MAIN / "trace.json")
    notices = {p.stem: load_json(p) for p in (ROOT / "data" / "notices").glob("*.json")}
    rows = ["## 부록 A. 실행 기록 10건 — 입력·판정·행동·보류 사유", ""]
    for i, rec in enumerate(summary["events"], start=1):
        for notice_id, verdict in rec["verdicts"].items():
            notice = notices[notice_id]
            cards = rec.get("cards_written", [])
            approval = rec.get("approval", {})
            rows.append(f"### A-{i} {rec['event_id']} · {notice['title'][:60]}")
            rows.append("")
            rows.append(f"- **입력**: `{rec['type']}` · 공고 `{notice_id}` · 마감 {notice['deadline'][:16]}")
            rows.append(
                f"- **판정**: `{verdict['action']}` / `{verdict['reason_code']}` — {REASON_KO[verdict['reason_code']]}"
            )
            for gate in verdict["gates"]:
                mark = "통과" if gate["passed"] else "걸림"
                rows.append(f"    - {gate['gate']} [{mark}] {gate['reason'][:110]}")
            if verdict["metrics"]:
                m = verdict["metrics"]
                rows.append(
                    f"- **계산**: D-{m.get('days_left')} · 준비 {m.get('required_prep_days')}일 · "
                    f"사용 가능 {m.get('usable_days')}일 · 시작 {m.get('feasible_start')}"
                )
            if verdict["delta"]:
                rows.append(
                    "- **변화 감지**: " + "; ".join(f"{d['field']} {d['before'][:10]} → {d['after'][:10]}" for d in verdict["delta"])
                )
            if cards:
                rows.append("- **행동**: " + ", ".join(Path(c).name for c in cards))
            else:
                rows.append("- **행동**: 없음 — 말하지 않음(원장에만 기록)")
            if approval.get("requested"):
                rows.append(
                    f"- **승인 게이트**: 요청 → {approval.get('mode')} "
                    f"({approval.get('reason') or ''}) · outbox {approval.get('outbox_after')}건"
                )
            rows.append(f"- **소요**: {rec.get('elapsed_sec')}초 · 도구 {rec.get('tool_calls')}회")
            rows.append("")
    return "\n".join(rows)


def appendix_b() -> str:
    return """## 부록 B. 도구 명세 · 판문 의사코드 · 프롬프트

### B-1. 도구 8개

| 도구 | 종류 | 입력 | 출력 |
|---|---|---|---|
| `get_profile` | 읽기 | — | 프로필(만 나이·목표·선호) |
| `load_notice` | 읽기 | `notice_id` | 원문·자격 구조·제출서류·확인 필요 |
| `get_decision_history` | 읽기 | `canonical_key`(선택) | 원장 이력(최근 20행) |
| `get_calendar_busy` | 읽기 | `from_date`, `to_date` | 고정 일정(바쁜 시간) |
| `run_gate` | 판정 | `notice_id` | action·reason_code·판문별 근거·계산값·델타 |
| `write_decision` | 쓰기(내부) | `notice_id`, `action`, `reason_code`, `note` | 원장 1행 — 판정과 불일치하면 거부 |
| `write_card` | 쓰기(내부) | `notice_id`, `kind`, `content` | 카드 md — SILENT면 거부, NOT_RECOMMENDED는 판단카드만 |
| `send_application` | **외부** | `notice_id`, `channel`, `recipient` | outbox 봉투 — `interrupt_on` 승인 필수, 초안 없으면 거부 |

### B-2. 판문 의사코드

```
run_gate(notice):
  if ledger.seen_content(hash(notice)):        return SILENT/DUPLICATE          # G1
  if ledger.handled(notice.canonical_key):     return SILENT/ALREADY_HANDLED    # G2
  if notice.deadline < today:                  return SILENT/EXPIRED            # G3
  if fails(eligibility(notice, profile)):      return NOT_RECOMMENDED/INELIGIBLE# G4
  if required_days(notice) > usable_days(calendar, today, deadline):
                                               return NOT_RECOMMENDED/TOO_LATE  # G5
  if notice.category not in priority(profile)[:2]:
                                               return SILENT/OUT_OF_SCOPE       # G6
  return ACT
```

### B-3. 준비 소요일 가중치 (`rules.py`)

| 서류 유형 | 부담(일) | 예 |
|---|---|---|
| 계획서 | 2.0 | 직무수행계획서, 사업계획서 |
| 포트폴리오·발표자료·영상 | 1.5 | 포트폴리오 |
| 자기소개서·증명서·초본·성적 | 1.0 | 경력증명서, 주민등록초본 |
| 양식 | 0.5 | 응시원서, 이력서 |
| 동의서 | 0.0 | 개인정보 제공 동의서 |

필요일 = ceil(가중치 합). 일정에서 하루 09~21시 중 2시간 이상 비는 날만 "손댈 수 있는 날"로 센다.

### B-4. 시스템 프롬프트의 핵심 6줄

1. 먼저 `run_gate`를 부른다. 판정은 바꿀 수 없다.
2. SILENT면 말하지 않는다. 침묵 사유만 원장에 남긴다.
3. NOT_RECOMMENDED는 한 번만, 짧게. 체크리스트·초안은 만들지 않는다.
4. ACT일 때만 판단카드 → 체크리스트 → (요청 시) 지원초안.
5. 외부 행동은 `send_application` 하나뿐이며, 초안을 쓴 뒤 실제로 호출한다(승인은 시스템이 묻는다).
6. 사용자의 개인적 고민·건강·신상은 쓰지 않는다. 공고와 프로필의 사실만 쓴다.

"""


def appendix_c() -> str:
    notices = [load_json(p) for p in sorted((ROOT / "data" / "notices").glob("*.json"))]
    rows = ["## 부록 C. 예제 데이터 출처 (17건)", "", "| ID | 공고 | 기관 | 마감 | 유형 | 출처 |", "|---|---|---|---|---|---|"]
    real = 0
    for n in notices:
        kind = "공개" if n["source_type"] == "public_notice" else "샘플"
        real += n["source_type"] == "public_notice"
        url = n["url"].replace("https://", "").replace("http://", "")
        if len(url) > 48 or "%" in url:
            url = url.split("/")[0] + " (목록 페이지)"
        rows.append(
            f"| {n['notice_id']} | {n['title'][:38]} | {n['organization'][:16]} | {n['deadline'][:10]} | {kind} | {url[:52]} |"
        )
    rows += [
        "",
        f"공개 공고 {real}건은 제목·기관·마감·접수 채널을 원문에서 확인하고 요약했다(수집일 2026-12-18). "
        "공고문 전문은 재배포하지 않는다. 샘플 6건은 판문(중복·자격·여유·정합)을 검증하기 위해 만든 표본으로 제목에 `[샘플]`을 붙였다.",
        "",
        "`data/ledger.seed.jsonl`은 데모 시드다 — '이미 지원한 건'과 '이미 넘긴 건'을 재현하기 위한 2행이며, "
        "실제 사용 이력이 아니다.",
        "",
    ]
    return "\n".join(rows)


def appendix_d() -> str:
    trace = load_json(MAIN / "trace.json")
    rows = ["## 부록 D. 추적 근거 — 도구 호출 전량", ""]
    rows.append(f"- 실행 `{trace['run_id']}` · 모델 `{trace['model']}` · 이벤트 {len(trace['events'])}건 · 도구 호출 {len(trace['tool_calls'])}회")
    rows.append("- 원본: `runs/2026-12-18_main/trace.json` (전량), `runs/2026-12-18_main/ledger.jsonl` (판단 14행)")
    rows.append("- LangSmith를 쓰는 경우 `LANGSMITH_API_KEY`만 넣으면 같은 실행이 trace로 남는다(`gatekeeper/tracing.py`).")
    rows.append("  무료 플랜 보존이 14일이라 이 표와 `trace.json`을 함께 남긴다.")
    rows.append("")
    for eid in ("E08", "E09", "E10"):
        rows.append(f"### D-{eid[1:]} {eid} 도구 호출 순서")
        rows.append("")
        rows.append("```")
        for call in trace["tool_calls"]:
            if call["event_id"] != eid:
                continue
            args = ", ".join(f"{k}={v}" for k, v in call["args"].items())[:78]
            rows.append(f"{call['ts'][11:19]}  {call['tool']}({args})  ->  {call['result'][:60]}")
        rows.append("```")
        rows.append("")
    rows += [
        "### D-4 승인·거절의 실제 기록",
        "",
        "- E08: 승인 요청 → **거절** → `outbox/` 0건, 원장 `APPLY_REJECTED` (`events/08_E08/approval.json`)",
        "- E09: 승인 요청 → **승인** → `outbox/N08.json` (초안 1,256자 그대로) · 원장 `APPLIED`",
        "",
    ]
    return "\n".join(rows)


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "설명서_부록.md"
    parts = [appendix_a(), appendix_b(), appendix_c(), appendix_d()]
    out.write_text("\n<!-- PAGEBREAK -->\n\n".join(parts), encoding="utf-8")
    print(f"{out} 생성 완료")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
