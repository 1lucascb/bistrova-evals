"""Human support handoff requests."""

from datetime import datetime, timezone
from uuid import uuid4

from bistrova.state import ApplicationState, application_state


def human_handoff(
    customer_id: str,
    reason: str,
    *,
    state: ApplicationState = application_state,
) -> dict[str, str]:
    """Record a human support request for later review or routing."""
    if not customer_id.strip():
        raise ValueError("customer_id must not be empty")
    if not reason.strip():
        raise ValueError("A handoff reason is required")

    request = {
        "id": str(uuid4()),
        "customer_id": customer_id,
        "reason": reason.strip(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "pending",
    }
    state.handoffs.append(request)
    return request.copy()
