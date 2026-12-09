from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime, timedelta, timezone

from app.api.deps import get_db, get_optional_user
from app.models.user import User
from app.models.project import Project
from app.models.calendar import CalendarEvent, EventType, EventPriority, EventStatus
from app.schemas.calendar import (
    CalendarEventCreate,
    CalendarEventRead,
    CalendarEventUpdate,
    ConflictCheckRequest,
    ConflictDetectionResult,
    ExecuteRescheduleRequest,
    DailyBriefingResponse,
)
from app.services.coordinator_agent import coordinator_agent

router = APIRouter(prefix="/calendar", tags=["Calendar & Coordinator Agent"])


def _to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _resolve_target_user_id(db: Session, requested_user_id: Optional[str], current_user: Optional[User]) -> str:
    if requested_user_id and requested_user_id != "default_user":
        exists = db.query(User.id).filter(User.id == requested_user_id).scalar()
        if exists:
            return exists
    if current_user:
        return current_user.id
    first_user = db.query(User).filter(User.email.ilike("%admin%")).first() or db.query(User).first()
    if not first_user:
        raise HTTPException(status_code=404, detail="No valid user found for calendar event")
    return first_user.id


@router.get("/events", response_model=List[CalendarEventRead])
def list_calendar_events(
    user_id: Optional[str] = Query(None, description="Target employee user ID"),
    days_ahead: int = Query(30, ge=1, le=90),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    target_user_id = user_id or (current_user.id if current_user else None)
    if not target_user_id:
        first_user = db.query(User).filter(User.email.ilike("%admin%")).first() or db.query(User).first()
        target_user_id = first_user.id if first_user else None

    if not target_user_id:
        return []

    start = datetime.utcnow() - timedelta(days=7)
    end = datetime.utcnow() + timedelta(days=days_ahead)

    events = (
        db.query(CalendarEvent)
        .filter(
            CalendarEvent.user_id == target_user_id,
            CalendarEvent.status != EventStatus.CANCELLED,
            CalendarEvent.start_time >= start,
            CalendarEvent.start_time <= end,
        )
        .order_by(CalendarEvent.start_time.asc())
        .all()
    )

    return [coordinator_agent._to_event_read(db, e) for e in events]


@router.post("/events", response_model=CalendarEventRead, status_code=status.HTTP_201_CREATED)
def create_calendar_event(
    event_in: CalendarEventCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    target_user_id = _resolve_target_user_id(db, event_in.user_id, current_user)
    start_dt = _to_naive_utc(event_in.start_time)
    end_dt = _to_naive_utc(event_in.end_time)

    if end_dt <= start_dt:
        raise HTTPException(status_code=400, detail="End time must be after start time.")

    clean_project_id = event_in.project_id.strip() if isinstance(event_in.project_id, str) and event_in.project_id.strip() else None
    if clean_project_id and not db.query(Project.id).filter(Project.id == clean_project_id).first():
        clean_project_id = None

    clean_organizer_id = event_in.organizer_id or (current_user.id if current_user else target_user_id)
    if clean_organizer_id and not db.query(User.id).filter(User.id == clean_organizer_id).first():
        clean_organizer_id = target_user_id

    event = CalendarEvent(
        user_id=target_user_id,
        title=event_in.title.strip(),
        description=event_in.description,
        event_type=event_in.event_type,
        priority=event_in.priority,
        status=EventStatus.CONFIRMED,
        start_time=start_dt,
        end_time=end_dt,
        organizer_id=clean_organizer_id,
        project_id=clean_project_id,
        attendees_json=event_in.attendees_json,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return coordinator_agent._to_event_read(db, event)


@router.post("/check-conflict", response_model=ConflictDetectionResult)
def check_conflict(
    body: ConflictCheckRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Checks for calendar collisions and returns the Coordinator Agent's
    Graph-Master priority analysis and autonomous negotiation dialogue.
    """
    target_user_id = _resolve_target_user_id(db, body.user_id, current_user)
    start_dt = _to_naive_utc(body.start_time)
    end_dt = _to_naive_utc(body.end_time)
    if end_dt <= start_dt:
        raise HTTPException(status_code=400, detail="End time must be after start time.")

    clean_project_id = body.project_id.strip() if isinstance(body.project_id, str) and body.project_id.strip() else None
    project_name = db.query(Project.name).filter(Project.id == clean_project_id).scalar() if clean_project_id else None

    return coordinator_agent.check_conflict(
        db=db,
        user_id=target_user_id,
        start_time=start_dt,
        end_time=end_dt,
        incoming_data={
            "user_id": target_user_id,
            "title": body.title.strip(),
            "event_type": body.event_type.value if hasattr(body.event_type, "value") else str(body.event_type),
            "priority": body.priority.value if hasattr(body.priority, "value") else str(body.priority),
            "start_time": start_dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
            "end_time": end_dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
            "project_id": clean_project_id,
            "project_name": project_name,
            "organizer_id": body.organizer_id or (current_user.id if current_user else target_user_id),
        },
    )


@router.post("/resolve-conflict")
def resolve_conflict(
    body: ExecuteRescheduleRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Executes the Coordinator Agent's approved reschedule plan.
    """
    return coordinator_agent.execute_reschedule_plan(
        db=db,
        event_to_move_id=body.event_to_reschedule_id,
        new_start=_to_naive_utc(body.new_start_time),
        new_end=_to_naive_utc(body.new_end_time),
        incoming_data=body.incoming_event_data,
    )


@router.get("/daily-briefing", response_model=DailyBriefingResponse)
def get_daily_briefing(
    user_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    target_user_id = user_id or (current_user.id if current_user else None)
    if not target_user_id:
        first_user = db.query(User).filter(User.email.ilike("%admin%")).first() or db.query(User).first()
        target_user_id = first_user.id if first_user else None

    if not target_user_id:
        raise HTTPException(status_code=404, detail="No user available for briefing")

    return coordinator_agent.generate_daily_briefing(db=db, user_id=target_user_id)


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_calendar_event(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    event = db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    db.delete(event)
    db.commit()
    return None


@router.post("/seed-scenario")
def seed_demo_calendar_scenario(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Seeds the exact Section 8 Proposal Scenario:
    1. Manjari has a protected 2-hour Deep Work Block on Project Apollo (Tuesday 2 PM - 4 PM).
    2. A routine Status Update meeting is scheduled at 4:00 PM.
    3. An incoming P0 Emergency Bug Fix meeting is requested at 2:00 PM, triggering the Coordinator Agent!
    """
    from scripts.seed_calendar import seed_proposal_calendar_scenario
    result = seed_proposal_calendar_scenario(db=db)
    return result
