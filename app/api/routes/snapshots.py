from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.snapshot import SnapshotResponse, SnapshotUpdate
from app.services import snapshot_service

router = APIRouter(tags=["Snapshots"])
DBSession = Annotated[Session, Depends(get_db)]


@router.post(
    "/api/v1/projects/{project_id}/snapshots",
    response_model=SnapshotResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_snapshot(project_id: UUID, db: DBSession) -> SnapshotResponse:
    snapshot = snapshot_service.create_snapshot(db, project_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return snapshot


@router.get(
    "/api/v1/projects/{project_id}/snapshots",
    response_model=list[SnapshotResponse],
)
def list_snapshots(
    project_id: UUID,
    db: DBSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
) -> list[SnapshotResponse]:
    snapshots = snapshot_service.list_snapshots(db, project_id, skip, limit)
    if snapshots is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return snapshots


@router.get("/api/v1/snapshots/{snapshot_id}", response_model=SnapshotResponse)
def get_snapshot(snapshot_id: UUID, db: DBSession) -> SnapshotResponse:
    snapshot = snapshot_service.get_snapshot(db, snapshot_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return snapshot


@router.patch("/api/v1/snapshots/{snapshot_id}", response_model=SnapshotResponse)
def update_snapshot(
    snapshot_id: UUID, snapshot_data: SnapshotUpdate, db: DBSession
) -> SnapshotResponse:
    snapshot = snapshot_service.get_snapshot(db, snapshot_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return snapshot_service.update_snapshot(db, snapshot, snapshot_data)


@router.delete(
    "/api/v1/snapshots/{snapshot_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_snapshot(snapshot_id: UUID, db: DBSession) -> Response:
    snapshot = snapshot_service.get_snapshot(db, snapshot_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    snapshot_service.delete_snapshot(db, snapshot)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
