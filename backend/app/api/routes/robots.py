from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.common import commit_or_raise_conflict
from app.database.dependencies import get_db
from app.models.robot import Robot
from app.schemas.robot import RobotCreate, RobotResponse, RobotUpdate


router = APIRouter(prefix="/api/robots", tags=["robots"])
DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get(
    "",
    response_model=list[RobotResponse],
    summary="List robots",
    description=(
        "Return robots ordered by database ID, optionally filtered by type or status."
    ),
)
def list_robots(
    session: DatabaseSession,
    robot_type: str | None = Query(default=None, pattern="^(AMR|AGV)$"),
    status_filter: str | None = Query(default=None, alias="status", min_length=1),
) -> list[Robot]:
    statement = select(Robot)
    if robot_type is not None:
        statement = statement.where(Robot.robot_type == robot_type)
    if status_filter is not None:
        statement = statement.where(Robot.status == status_filter)
    return list(session.scalars(statement.order_by(Robot.id)).all())


@router.get(
    "/{robot_id}",
    response_model=RobotResponse,
    responses={404: {"description": "Robot not found"}},
    summary="Get a robot",
)
def get_robot(robot_id: int, session: DatabaseSession) -> Robot:
    robot = session.get(Robot, robot_id)
    if robot is None:
        raise HTTPException(status_code=404, detail="Robot not found")
    return robot


@router.post(
    "",
    response_model=RobotResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Robot code already exists"}},
    summary="Create a robot",
)
def create_robot(payload: RobotCreate, session: DatabaseSession) -> Robot:
    robot = Robot(**payload.model_dump())
    session.add(robot)
    commit_or_raise_conflict(session)
    session.refresh(robot)
    return robot


@router.put(
    "/{robot_id}",
    response_model=RobotResponse,
    responses={
        404: {"description": "Robot not found"},
        409: {"description": "Robot code already exists"},
    },
    summary="Update a robot",
)
def update_robot(
    robot_id: int, payload: RobotUpdate, session: DatabaseSession
) -> Robot:
    robot = session.get(Robot, robot_id)
    if robot is None:
        raise HTTPException(status_code=404, detail="Robot not found")
    for field, value in payload.model_dump().items():
        setattr(robot, field, value)
    commit_or_raise_conflict(session)
    session.refresh(robot)
    return robot


@router.delete(
    "/{robot_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"description": "Robot not found"}},
    summary="Delete a robot",
)
def delete_robot(robot_id: int, session: DatabaseSession) -> Response:
    robot = session.get(Robot, robot_id)
    if robot is None:
        raise HTTPException(status_code=404, detail="Robot not found")
    session.delete(robot)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
