from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.common import commit_or_raise_conflict
from app.database.dependencies import get_db
from app.models.equipment import Equipment
from app.schemas.equipment import EquipmentCreate, EquipmentResponse


router = APIRouter(prefix="/api/equipment", tags=["equipment"])
DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get(
    "",
    response_model=list[EquipmentResponse],
    summary="List equipment",
    description="Return all registered equipment ordered by database ID.",
)
def list_equipment(session: DatabaseSession) -> list[Equipment]:
    return list(session.scalars(select(Equipment).order_by(Equipment.id)).all())


@router.post(
    "",
    response_model=EquipmentResponse,
    status_code=201,
    responses={409: {"description": "Equipment code already exists"}},
    summary="Create equipment",
)
def create_equipment(
    payload: EquipmentCreate, session: DatabaseSession
) -> Equipment:
    equipment = Equipment(**payload.model_dump())
    session.add(equipment)
    commit_or_raise_conflict(session)
    session.refresh(equipment)
    return equipment
