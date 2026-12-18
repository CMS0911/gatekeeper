# 문지기 (Gatekeeper)

> 공고 스무 건이 쏟아져도, **말을 거는 건 하루 두세 건**. 나머지는 "왜 넘겼는지"만 원장에 남긴다.

LangChain **Personal Agent Hackathon** 출품작. Deep Agents(0.7.53) 기반 1인 비서.
지원 공고(채용·창업지원·공모전)를 대신 읽고 **지원할 것 / 조용히 넘길 것**을 가른 뒤,
남은 건의 **판단카드 · 마감 역산 체크리스트 · 지원초안**까지 만든다. 발송은 **승인 후에만**.

- 팀: 최민서 (1인)
- 실행 모델: `google_genai:gemini-3.1-flash-lite`
- 실행 기록: [`runs/2026-12-18_main/SUMMARY.md`](runs/2026-12-18_main/SUMMARY.md) — 공고 13건 판정(재도착 1건 포함 14행), **말을 건 8건 / 침묵 6건**

---

## 1. 실행 3줄

```bash
pip install -r requirements.txt
export GOOGLE_API_KEY=<Google AI Studio 키>       # 또는 LANGSMITH_API_KEY를 넣으면 trace도 남는다
python run.py --tag my-run
```

결과는 `runs/<run_id>/`에 생긴다: `SUMMARY.md`(요약) · `ledger.jsonl`(침묵까지 남는 원장) · `cards/`(산출물) · `outbox/`(승인 후 발송 봉투).

```bash
python run.py --dry-run                 # LLM 없이 판문만 (0.1초, 회귀 확인용)
python run.py --profile data/profile_startup.json --tag startup   # 개인화 A/B
python run.py --only E08                # 이벤트 하나만
pytest -q                               # 판문·가드레일 테스트 20개
```

`GATEKEEPER_TODAY=2026-12-18`을 주면 판정 기준일을 고정해 **언제 돌려도 같은 결과**가 난다(심사 재현용).

---

## 2. 무엇이 달라지는가

| | 사용 전 | 사용 후 |
|---|---|---|
| 하루 공고 13건을 읽는 데 | 30~60분 (원문 열고 자격 대조) | 0분 (에이전트가 먼저 판정) |
| 사용자가 보는 것 | 공고 목록 전부 | **판단카드 3~5건** + 오늘 할 일 3개 |
| 놓치는 것 | 마감 임박 공고, 변경 공고 | 변경 감지 시 다시 판정, 임박 건 우선 카드 |
| 판단 근거 | 기억 | `ledger.jsonl` — 말하지 않은 이유까지 14행 |

이번 실행(2026-12-18)에서 **공고 13건 중 8건만 말을 걸고 6건은 조용히 넘겼다.**
6건의 사유는 중복 1 · 이미 지원 1 · 마감 경과 1 · 목표 밖 1 · 일일 상한 2다.

---

## 3. 구조

```
이벤트(로컬 재생)          판문 6개(결정적 코드)              Deep Agents                산출물
─────────────────    ─────────────────────────    ──────────────────────────    ──────────────────
notice_arrived   →   G1 중복   G2 상태   G3 마감   →   요건심사관(서브에이전트)   →   판단카드.md
notice_updated   →   G4 자격   G5 여유   G6 정합   →   메인: 설명·초안 작성       →   체크리스트.md
daily_batch      →   (세션) 일일 상한              →   send_application ──승인──→   지원초안.md
                                                   →   ledger.jsonl(침묵 포함)    →   outbox/
```

- **판정은 코드, 문장은 LLM.** 게이트는 `gatekeeper/gates.py`의 순수 함수다. LLM은 `run_gate`로 판정을 받고, 그 판정과 다른 행동을 기록하려 하면 도구가 거부한다.
- **침묵도 기록.** SILENT 판정에도 `write_decision`으로 원장에 한 줄을 남긴다. "왜 말하지 않았는가"가 채점 대상이기 때문이다.

### 판문 6개

| | 판문 | 판정 | 나가면 |
|---|---|---|---|
| G1 | 중복 — 내용 지문(해시)이 이미 처리됨 | 침묵 | `DUPLICATE` |
| G2 | 상태 — 이미 지원·정리 완료 | 침묵 | `ALREADY_HANDLED` |
| G3 | 마감 — 마감 경과 | 침묵 | `EXPIRED` |
| G4 | 자격 — 연령·사업자·신분·지역·팀·경력 조항 대조 | 추천 안 함 | `INELIGIBLE` |
| G5 | 여유 — 준비 소요일 > 일정상 손댈 수 있는 날 | 추천 안 함 | `TOO_LATE` |
| G6 | 정합 — 현재 목표와 다른 분야 | 침묵 | `OUT_OF_SCOPE` |
| S | 일일 상한(배치) — 하루 카드 수 초과 | 침묵 | `DAILY_CAP` |

### 도구 8개

| 도구 | 종류 | 하는 일 |
|---|---|---|
| `get_profile` · `load_notice` · `get_decision_history` · `get_calendar_busy` | 읽기 | 프로필·원문·이력·일정 |
| `run_gate` | 판정 | 6개 판문 실행, 근거 반환 |
| `write_decision` · `write_card` | 쓰기(내부) | 원장 기록 / 산출물 저장 |
| `send_application` | **외부** | 지원서 발송 — `interrupt_on` 승인 필수, 데모에서는 `outbox/`에 봉투 저장 |

---

## 4. 통제 장치 3겹

1. **판정 우회 금지** — `write_decision`은 `run_gate` 결과와 action·reason이 다르면 거부한다.
2. **소음 금지** — `write_card`는 SILENT 판정에서 거부한다. 말하지 않기로 한 건에 카드를 만들 수 없다.
3. **승인 없는 외부 행동 금지** — `send_application`은 `create_deep_agent(interrupt_on={"send_application": True})`로 묶여 있어 실행 전에 멈춘다. 거절하면 발송되지 않고 원장에 `APPLY_REJECTED`가 남는다(`runs/2026-12-18_main/events/08_E08/approval.json`).

---

## 5. 개인화 — 스위치 하나

`data/profile.json`의 `goal`(`employment` ↔ `startup_funding`)만 바꿔 같은 이벤트 10건을 다시 돌린 결과:

| | employment | startup_funding |
|---|---|---|
| 말을 건 건 | 8건 | 4건 |
| 창업 공고(N01) | 침묵(OUT_OF_SCOPE) | **카드(ACT)** |
| 서울시·국회 임기제 | 카드 | 침묵(OUT_OF_SCOPE) |

`runs/2026-12-18_main/SUMMARY.md` ↔ `runs/2026-12-18_startup/SUMMARY.md`.

---

## 6. 데이터

- `data/notices/*.json` 17건 = **공개 공고 11건**(제목·기관·마감·접수 채널을 원문에서 확인, 출처 URL·수집일 기재) + **샘플 6건**(제목에 `[샘플]`, 판문 검증용).
- 공고문 전문은 재배포하지 않는다. 요약과 조항 인용만 담고, 원문 확인이 필요한 항목은 `eligibility.verification_needed`에 남긴다.
- `data/ledger.seed.jsonl`은 데모용 시드다(이미 지원한 건·이미 넘긴 건을 재현하기 위한 것).
- `tools/build_dataset.py`가 위 파일을 만든다 — 데이터의 출처를 코드로 확인할 수 있다.

## 제출물 (해커톤)

| 항목 | 위치 |
|---|---|
| 설명서 10쪽 + 부록 A~D | `docs/langchain-hackathon_최민서_설명서_v1.pdf` (원본 `docs/설명서_본문.md` · `docs/설명서_부록.md`) |
| 데모 영상 1분 44초 | `docs/문지기_데모.mp4` — 실제 실행 기록을 화면으로 재생 + 나레이션 |
| 실행 기록 | `runs/2026-12-18_main/` (판단 14행 · 카드 13장 · outbox 1건) |
| 문서 재생성 | `python tools/build_pdf.py` · `python tools/gen_appendix.py` · `python tools/make_video.py` |

## 7. 알려진 한계
- **이벤트는 로컬 파일 재생**이다. 실시간 수집(크롤러·메일함 감시)은 없다. 대회 요건상 "로컬 이벤트 재생"도 인정된다.
- 자격 조항은 **미리 구조화한 값**을 쓴다. 원문에서 자동 추출하는 단계는 요건심사관 서브에이전트가 대조표로 보조하지만, 최종 판정에 쓰이는 값은 사람이 한 번 확인한 구조화 데이터다.
- 준비 소요일은 서류별 작성 부담 가중치(`rules.py`)로 추정한 값이다. 실제 소요와 다를 수 있다.
- 일정은 `data/calendar.json`의 고정 예제다(구글 캘린더 연동은 범위 밖).
- `send_application`은 실제로 전송하지 않고 `outbox/`에 봉투를 쓴다(심사 재현 시 외부로 나가지 않도록).
- LangSmith trace는 무료 플랜 보존 14일이라, `trace.json`(도구 호출 전량)과 PDF 부록을 함께 남긴다.

## 8. Deep Agents가 한 일

- `create_deep_agent(model, tools, system_prompt, subagents=[요건심사관], interrupt_on, checkpointer)` — **에이전트 루프·도구 호출·승인 중단·스레드 상태**를 프레임워크가 담당.
- 서브에이전트 **요건심사관**: 공고 원문만 읽고 자격·서류·마감 대조표를 돌려준다(컨텍스트 분리).
- 승인 게이트: `HumanInTheLoopMiddleware`가 `send_application` 호출 직전에 멈추고, 러너가 `Command(resume=...)`로 승인·거절을 주입한다.

## 9. 기존 자산과 새로 구현한 범위

| 구분 | 내용 |
|---|---|
| 기존(참고만) | `bemyagent-mcp-server`의 "규칙표 JSON + 결정적 판정 + 테스트" 구조 패턴 |
| **새로 구현** | 판문 6개·도구 8개·이벤트 하네스·원장·카드 렌더러·개인화 A/B·데이터 17건·테스트 20개 전부 |

도메인(지원 공고 관문)과 코드는 새로 만들었다. 기존 출품작 코드는 한 줄도 쓰지 않았다.

## 10. 라이선스

MIT. 예제 공고 데이터는 각 기관 공개 공고를 요약·인용한 것으로, 원문 권리는 각 기관에 있다.
