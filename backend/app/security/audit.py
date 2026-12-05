import logging
from typing import Optional

logger = logging.getLogger("security.audit")


def audit_log(
    action: str,
    detail: str,
    allowed: bool = True,
    thread_id: Optional[str] = None,
) -> None:
    """Records a structured security audit event for tool/workspace operations."""
    status = "ALLOWED" if allowed else "BLOCKED"
    logger.info("[AUDIT:%s] action=%s thread=%s detail=%s", status, action, thread_id or "-", detail)
