from uuid import UUID

from sqlalchemy.orm import Session

from app.models.project import ProjectModel
from app.schemas.project import ProjectCreate, ProjectUpdate


def create_project(db: Session, project_data: ProjectCreate) -> ProjectModel:
    project = ProjectModel(**project_data.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def list_projects(db: Session, skip: int = 0, limit: int = 100) -> list[ProjectModel]:
    return (
        db.query(ProjectModel)
        .order_by(ProjectModel.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_project(db: Session, project_id: UUID) -> ProjectModel | None:
    return db.query(ProjectModel).filter(ProjectModel.id == project_id).first()


def update_project(
    db: Session, project: ProjectModel, project_data: ProjectUpdate
) -> ProjectModel:
    for field, value in project_data.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: ProjectModel) -> None:
    db.delete(project)
    db.commit()
