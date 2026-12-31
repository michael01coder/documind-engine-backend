import uuid

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.database import Base


class ProjectModel(Base):
    __tablename__ = "projects"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    primary_language = Column(String(64), nullable=True)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    snapshots = relationship(
        "CodeSnapshotModel",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class CodeSnapshotModel(Base):
    __tablename__ = "code_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "version_number", name="uq_code_snapshots_project_version"
        ),
    )

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number = Column(Integer, nullable=False)
    status = Column(String(32), server_default="PENDING", nullable=False)
    file_count = Column(Integer, server_default="0", nullable=False)
    symbol_count = Column(Integer, server_default="0", nullable=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    project = relationship("ProjectModel", back_populates="snapshots")
    chunks = relationship(
        "CodeChunkModel",
        back_populates="snapshot",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    generated_docs = relationship(
        "GeneratedDocModel",
        back_populates="snapshot",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
