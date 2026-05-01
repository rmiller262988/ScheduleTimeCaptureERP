from fastapi import APIRouter

router = APIRouter()

@router.post("/{entity_type}/{entity_id}/approve")
def approve_entity(entity_type: str, entity_id: int):
    return {"approved": True}