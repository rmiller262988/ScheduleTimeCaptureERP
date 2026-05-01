from fastapi import APIRouter

router = APIRouter()

@router.get("/")
def list_exports():
    return {"exports": []}

@router.get("/{export_id}")
def export_status(export_id: int):
    return {"export_id": export_id, "status": "SENT"}