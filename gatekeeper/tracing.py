"""LangSmith trace 내보내기 — 14일 보존 이후에도 근거가 남도록 JSON으로 떠 둔다."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def tracing_enabled() -> bool:
    return bool(os.environ.get("LANGSMITH_API_KEY")) and os.environ.get(
        "LANGSMITH_TRACING", ""
    ).lower() in {"true", "1"}


def export_run(run_id: str, out_path: Path, project: str | None = None) -> dict[str, Any]:
    """실행(run)에 붙은 LangSmith trace를 JSON으로 저장한다. 키가 없으면 건너뛴다."""
    project = project or os.environ.get("LANGSMITH_PROJECT", "gatekeeper")
    if not tracing_enabled():
        return {"exported": False, "reason": "LANGSMITH_API_KEY 또는 LANGSMITH_TRACING 없음"}
    try:
        from langsmith import Client

        client = Client()
        runs = list(
            client.list_runs(
                project_name=project,
                filter=f'eq(metadata.gatekeeper_run, "{run_id}")',
            )
        )
        rows = []
        for run in runs:
            rows.append(
                {
                    "id": str(run.id),
                    "name": run.name,
                    "run_type": run.run_type,
                    "start_time": run.start_time.isoformat() if run.start_time else None,
                    "end_time": run.end_time.isoformat() if run.end_time else None,
                    "status": run.status,
                    "inputs": run.inputs,
                    "outputs": run.outputs,
                    "extra": run.extra,
                    "trace_id": str(run.trace_id) if run.trace_id else None,
                }
            )
        out_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return {"exported": True, "count": len(rows), "path": str(out_path), "project": project}
    except Exception as exc:  # noqa: BLE001 - trace 실패가 실행을 망치면 안 된다
        return {"exported": False, "reason": f"{type(exc).__name__}: {exc}"}
