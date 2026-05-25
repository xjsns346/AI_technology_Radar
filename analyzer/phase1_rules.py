"""Phase 1: 规则初筛 — 纯规则判断，不调 LLM"""

from __future__ import annotations

import yaml
from pathlib import Path

_RULES_PATH = Path(__file__).resolve().parent.parent / "scheduler" / "phase1_rules.yaml"


def load_rules() -> dict:
    with open(_RULES_PATH) as f:
        return yaml.safe_load(f)


def rules_check(title: str, language: str, keywords: list[str]) -> bool:
    title_lower = title.lower()
    if len(title) < 10:
        return False
    if language not in ("en", "zh"):
        return False
    if not any(k in title_lower for k in keywords):
        return False
    return True
