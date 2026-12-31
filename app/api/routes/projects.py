from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate
from app.services import project_service

router = APIRouter(prefix="/api/v1/projects", tags=["Projects"])
DBSession = Annotated[Session, Depends(get_db)]


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(project_data: ProjectCreate, db: DBSession) -> ProjectResponse:
    return project_service.create_project(db, project_data)


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    db: DBSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
) -> list[ProjectResponse]:
    return project_service.list_projects(db, skip=skip, limit=limit)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: UUID, db: DBSession) -> ProjectResponse:
    project = project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: UUID,
    project_data: ProjectUpdate,
    db: DBSession,
) -> ProjectResponse:
    if not project_data.model_fields_set:
        raise HTTPException(status_code=400, detail="No project fields supplied")
    if "name" in project_data.model_fields_set and project_data.name is None:
        raise HTTPException(status_code=422, detail="Project name cannot be null")

    project = project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project_service.update_project(db, project, project_data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: UUID, db: DBSession) -> Response:
    project = project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    project_service.delete_project(db, project)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
