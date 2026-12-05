from typing import Any
from langgraph.types import interrupt


def require_approval(action: str, summary: str, details: dict[str, Any]) -> bool:
    """
    Pauses LangGraph execution using interrupt() until the user approves or rejects
    the requested workspace mutation or command via POST /api/approvals.
    """
    decision = interrupt(
        {
            "type": "approval_required",
            "action": action,
            "summary": summary,
            "details": details,
        }
    )
    if isinstance(decision, dict):
        return bool(decision.get("approved", False))
    return bool(decision)
