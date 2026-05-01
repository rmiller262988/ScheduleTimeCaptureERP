from datetime import datetime, timezone


def approve(entity_type: str, entity_id: int, approver_id: str):
    return {
        "entity_type": entity_type,
        "entity_id": entity_id,
        "approver_id": approver_id,
        "status": "APPROVED",
        "approved_at": datetime.now(timezone.utc),
    }