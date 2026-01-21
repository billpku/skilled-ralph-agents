"""Minimal evaluation helpers for RALPH.

RALPH Pattern: LLM is the judge, not Python code.
- Agent self-evaluates using skill criteria
- Agent writes workspace/evaluation.json
- Agent decides when to say DONE

This file only contains:
- File existence checks
- Simple JSON initialization helpers
"""

import json
from pathlib import Path

from .workspace import get_active_workspace, get_workspace_root


def _get_workspace_dir() -> Path:
    """Get the current workspace directory (active topic or root)."""
    active = get_active_workspace()
    return active if active else get_workspace_root()


def is_output_complete() -> bool:
    """Check if skill output is complete (skill-agnostic).

    Checks for evaluation.json with a passing score.
    All skills write evaluation.json, making this universal.
    The LLM evaluates quality via self-evaluation in SKILL.md.
    """
    ws = _get_workspace_dir()
    eval_path = ws / "evaluation.json"

    if not eval_path.exists():
        return False

    try:
        evaluation = json.loads(eval_path.read_text())
        # Check if score meets threshold (default 70)
        # Skills may use different key names: "score", "total_score", or "weighted_score"
        score = evaluation.get("score") or evaluation.get("total_score") or evaluation.get("weighted_score") or 0
        return score >= 70
    except (json.JSONDecodeError, IOError):
        return False


def get_evaluation_from_workspace() -> dict:
    """Read the LLM's self-evaluation from workspace/evaluation.json.

    Returns the evaluation dict if exists, otherwise empty dict.
    This is for DISPLAY purposes only - the LLM is the judge.
    """
    ws = _get_workspace_dir()
    eval_path = ws / "evaluation.json"

    if not eval_path.exists():
        return {}

    try:
        return json.loads(eval_path.read_text())
    except (json.JSONDecodeError, IOError):
        return {}


# NOTE: save_knowledge_map() removed - YouTube-specific, skills create their own files


# =============================================================================
# REMOVED (LLM handles all evaluation via skill criteria):
# - score_dimension()
# - score_quality()
# - identify_blind_spots()
# - evaluate_quality()
# - get_dimension_weights()
# - _load_skill_evaluation_config()
# - save_blind_spots()
# - verify_output()
# - set_current_skill()
# - get_current_skill()
# =============================================================================
