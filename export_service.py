def mark_export_status(export_id: int, status: str, ref: str | None = None):
    return {
        "export_id": export_id,
        "status": status,
        "reference": ref
    }