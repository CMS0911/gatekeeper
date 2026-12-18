#!/usr/bin/env python3
"""문지기 실행 진입점.

    python run.py                       # 전체 이벤트 재생
    python run.py --dry-run             # LLM 없이 판문만
    python run.py --only E08            # 이벤트 하나만
    python run.py --profile data/profile_startup.json --tag startup
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gatekeeper.runner import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
