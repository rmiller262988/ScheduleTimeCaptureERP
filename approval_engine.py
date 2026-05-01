from datetime import datetime, timezone


def resolve_approver(employee_id, hierarchy, delegations):
    now = datetime.now(timezone.utc)

    for delegation in delegations:
        start = delegation.start_date
        end = delegation.end_date
        # Normalise naive datetimes stored in DB to UTC-aware before comparing.
        if start is not None and start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        if end is not None and end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        if start is not None and end is not None and start <= now <= end:
            return delegation.to_user

    return hierarchy.manager_id