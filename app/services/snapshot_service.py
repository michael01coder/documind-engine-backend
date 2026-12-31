from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.project import CodeSnapshotModel, ProjectModel
from app.schemas.snapshot import SnapshotUpdate


def create_snapshot(db: Session, project_id: UUID) -> CodeSnapshotModel | None:
    # Lock the parent project row so concurrent uploads for this project
    # cannot calculate the same next version number.
    project = (
        db.query(ProjectModel)
        .filter(ProjectModel.id == project_id)
        .with_for_update()
        .first()
    )
    if project is None:
        return None

    latest_version = (
        db.query(func.max(CodeSnapshotModel.version_number))
        .filter(CodeSnapshotModel.project_id == project_id)
        .scalar()
    )
    snapshot = CodeSnapshotModel(
        project_id=project_id,
        version_number=(latest_version or 0) + 1,
        status="PENDING",
        file_count=0,
        symbol_count=0,
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def list_snapshots(
    db: Session, project_id: UUID, skip: int = 0, limit: int = 100
) -> list[CodeSnapshotModel] | None:
    project_exists = (
        db.query(ProjectModel.id).filter(ProjectModel.id == project_id).first()
    )
    if project_exists is None:
        return None
    return (
        db.query(CodeSnapshotModel)
        .filter(CodeSnapshotModel.project_id == project_id)
        .order_by(CodeSnapshotModel.version_number.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_snapshot(db: Session, snapshot_id: UUID) -> CodeSnapshotModel | None:
    return (
        db.query(CodeSnapshotModel).filter(CodeSnapshotModel.id == snapshot_id).first()
    )


def update_snapshot(
    db: Session, snapshot: CodeSnapshotModel, snapshot_data: SnapshotUpdate
) -> CodeSnapshotModel:
    for field, value in snapshot_data.model_dump(exclude_unset=True).items():
        setattr(snapshot, field, value)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def delete_snapshot(db: Session, snapshot: CodeSnapshotModel) -> None:
    db.delete(snapshot)
    db.commit()
