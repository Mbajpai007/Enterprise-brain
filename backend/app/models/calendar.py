import uuid
from datetime import datetime
from sqlalchemy import String, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from app.db.session import Base


class EventType(str, enum.Enum):
    DEEP_WORK = "DEEP_WORK"
    MEETING = "MEETING"
    SPRINT_REVIEW = "SPRINT_REVIEW"
    ONE_ON_ONE = "ONE_ON_ONE"
    EMERGENCY_FIX = "EMERGENCY_FIX"


class EventPriority(str, enum.Enum):
    P0_CRITICAL = "P0_CRITICAL"
    P1_HIGH = "P1_HIGH"
    P2_MEDIUM = "P2_MEDIUM"
    P3_LOW = "P3_LOW"


class EventStatus(str, enum.Enum):
    CONFIRMED = "CONFIRMED"
    RESCHEDULE_PROPOSED = "RESCHEDULE_PROPOSED"
    CANCELLED = "CANCELLED"


class CalendarEvent(Base):
    __tablename__ = "calendar_events"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    event_type: Mapped[EventType] = mapped_column(SAEnum(EventType), default=EventType.MEETING, nullable=False)
    priority: Mapped[EventPriority] = mapped_column(SAEnum(EventPriority), default=EventPriority.P2_MEDIUM, nullable=False)
    status: Mapped[EventStatus] = mapped_column(SAEnum(EventStatus), default=EventStatus.CONFIRMED, nullable=False)
    
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    
    organizer_id: Mapped[str | None] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    project_id: Mapped[str | None] = mapped_column(String, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    attendees_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON list of user IDs / names
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", foreign_keys=[user_id])
    organizer = relationship("User", foreign_keys=[organizer_id])
    project = relationship("Project", foreign_keys=[project_id])
