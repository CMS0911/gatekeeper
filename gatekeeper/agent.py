"""에이전트 조립 — Deep Agents + 도구 8개 + 서브에이전트 1명 + 승인 게이트."""

from __future__ import annotations

from typing import Any

from deepagents import create_deep_agent
from langgraph.checkpoint.memory import InMemorySaver

from gatekeeper.config import DEFAULT_MODEL
from gatekeeper.prompts import EXTRACTOR_PROMPT, SYSTEM_PROMPT
from gatekeeper.tools import Session, build_tools


def build_agent(session: Session, model: str | None = None) -> Any:
    tools = build_tools(session)
    by_name = {t.name: t for t in tools}
    return create_deep_agent(
        model=model or DEFAULT_MODEL,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        subagents=[
            {
                "name": "요건심사관",
                "description": (
                    "공고 원문 하나를 읽고 자격 조항·제출서류·마감·확인 필요 항목을 대조표로 돌려준다. "
                    "판단카드에 붙일 '원문 대조표'가 필요할 때 부른다."
                ),
                "system_prompt": EXTRACTOR_PROMPT,
                "tools": [by_name["load_notice"], by_name["submit_extraction"]],
                "model": model or DEFAULT_MODEL,
            }
        ],
        # 외부로 나가는 유일한 도구 — 승인 없이는 실행되지 않는다.
        interrupt_on={"send_application": True},
        checkpointer=InMemorySaver(),
        name="gatekeeper",
    )
