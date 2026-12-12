import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.core.config import settings
from app.db.database import Base


class CodeChunkModel(Base):
    __tablename__ = "code_chunks"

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
    file_path = Column(String(512), nullable=False)
    language = Column(String(64), nullable=True)
    symbol_name = Column(String(255), nullable=False)
    symbol_type = Column(String(64), nullable=False)
    line_start = Column(Integer, nullable=False)
    line_end = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    content_hash = Column(String(64), nullable=False, index=True)
    change_type = Column(String(32), nullable=True)
    struct_weight = Column(Float, server_default="1.0", nullable=False)
    centrality_score = Column(Float, server_default="0.0", nullable=False)
    metadata_json = Column(JSONB, nullable=True)
    embedding = Column(Vector(settings.embedding_dim), nullable=True)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    snapshot = relationship("CodeSnapshotModel", back_populates="chunks")

    __table_args__ = (
        Index(
            "ix_code_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )
