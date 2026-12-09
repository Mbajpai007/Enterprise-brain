import uuid
from datetime import datetime
from sqlalchemy import String, Text, Integer, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from app.db.session import Base


class DocumentType(str, enum.Enum):
    PROJECT_SPEC = "PROJECT_SPEC"
    MEETING_TRANSCRIPT = "MEETING_TRANSCRIPT"
    POLICY = "POLICY"
    TECHNICAL_DOC = "TECHNICAL_DOC"
    GENERAL = "GENERAL"


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    doc_type: Mapped[DocumentType] = mapped_column(
        SAEnum(DocumentType), default=DocumentType.GENERAL, nullable=False
    )
    
    # Metadata & Associations
    department_id: Mapped[str | None] = mapped_column(String, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    project_id: Mapped[str | None] = mapped_column(String, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    author_id: Mapped[str | None] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_uri: Mapped[str | None] = mapped_column(String(500), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    access_tier: Mapped[str] = mapped_column(String(50), default="INTERNAL", nullable=False)  # PUBLIC, INTERNAL, RESTRICTED_HR_ONLY
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    department = relationship("Department", foreign_keys=[department_id])
    project = relationship("Project", foreign_keys=[project_id])
    author = relationship("User", foreign_keys=[author_id])
