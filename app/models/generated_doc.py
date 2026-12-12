import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.database import Base


class GeneratedDocModel(Base):
    __tablename__ = "generated_docs"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    snapshot_id = Column(
        UUID(as_uuid=True),
        ForeignKey("code_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number = Column(Integer, nullable=False)
    markdown_content = Column(Text, nullable=True)
    docx_path = Column(String(512), nullable=True)
    pdf_path = Column(String(512), nullable=True)
    changelog_summary = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    snapshot = relationship("CodeSnapshotModel", back_populates="generated_docs")
