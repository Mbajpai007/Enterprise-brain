from pydantic import BaseModel, Field, field_serializer
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from app.models.calendar import EventType, EventPriority, EventStatus


def _serialize_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class CalendarEventBase(BaseModel):
    title: str = Field(..., max_length=255)
    description: Optional[str] = None
    event_type: EventType = Field(default=EventType.MEETING)
    priority: EventPriority = Field(default=EventPriority.P2_MEDIUM)
    start_time: datetime
    end_time: datetime
    organizer_id: Optional[str] = None
    project_id: Optional[str] = None
    attendees_json: Optional[str] = None


class CalendarEventCreate(CalendarEventBase):
    user_id: Optional[str] = None


class CalendarEventUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    event_type: Optional[EventType] = None
    priority: Optional[EventPriority] = None
    status: Optional[EventStatus] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None


class CalendarEventRead(CalendarEventBase):
    id: str
    user_id: str
    status: EventStatus
    user_name: Optional[str] = None
    organizer_name: Optional[str] = None
    project_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    @field_serializer("start_time", "end_time", "created_at", "updated_at")
    def serialize_datetimes(self, value: datetime) -> str:
        return _serialize_utc(value)

    class Config:
        from_attributes = True


class ConflictCheckRequest(BaseModel):
    user_id: Optional[str] = None
    title: str
    start_time: datetime
    end_time: datetime
    event_type: EventType = EventType.MEETING
    priority: EventPriority = EventPriority.P2_MEDIUM
    project_id: Optional[str] = None
    organizer_id: Optional[str] = None


class ConflictDetectionResult(BaseModel):
    has_conflict: bool
    conflict_type: str  # "DEEP_WORK_OVERLAP", "ROUTINE_OVERLAP", "NONE"
    conflicting_event: Optional[CalendarEventRead] = None
    incoming_event: Dict[str, Any]
    graph_priority_analysis: str
    negotiation_dialogue: str
    proposed_reschedule_slot: Optional[Dict[str, Any]] = None
    can_auto_reschedule: bool = False


class ExecuteRescheduleRequest(BaseModel):
    event_to_reschedule_id: str
    new_start_time: datetime
    new_end_time: datetime
    incoming_event_data: Optional[Dict[str, Any]] = None


class PreMeetingPrepItem(BaseModel):
    meeting_title: str
    start_time: datetime
    end_time: datetime
    attendees: List[str]
    project_name: Optional[str] = None
    context_brief: str
    cited_sources: List[str] = Field(default_factory=list)

    @field_serializer("start_time", "end_time")
    def serialize_prep_datetimes(self, value: datetime) -> str:
        return _serialize_utc(value)


class DailyBriefingResponse(BaseModel):
    user_name: str
    date_formatted: str
    focus_hours_today: float
    meetings_count: int
    conflicts_detected: int
    executive_summary: str
    events_today: List[CalendarEventRead]
    pre_meeting_preps: List[PreMeetingPrepItem] = Field(default_factory=list)
