"""
Seed script to set up the Section 8 Proposal Scenario:
"Resolving a Deep Work Conflict"

Creates:
1. Protected Focus Block: "Deep Work Focus Block: Project Apollo Architecture" (2:00 PM - 4:00 PM)
2. Routine Status Meeting: "Weekly Cross-Functional Status Update" (4:00 PM - 4:45 PM)
3. Morning Standup: "Sprint 24 Standup" (9:30 AM - 10:15 AM)
"""

import sys
import os
import uuid
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.db.session import SessionLocal, Base, engine
from app.models.calendar import CalendarEvent, EventType, EventPriority, EventStatus
from app.models.user import User
from app.models.project import Project


def seed_proposal_calendar_scenario(db=None):
    close_at_end = False
    if db is None:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        close_at_end = True

    try:
        # Find Primary User (Admin or first employee)
        user = db.query(User).filter(User.email.ilike("%admin%")).first() or db.query(User).first()
        if not user:
            print("[Seed Calendar] No user found to seed events.")
            return {"status": "error", "message": "No user found in database"}

        # Find Project Apollo or create if missing
        project = db.query(Project).filter(Project.name.ilike("%Apollo%")).first()
        proj_id = project.id if project else None

        # Organizer colleague (e.g. Sarah Chen or second user)
        organizer = db.query(User).filter(User.id != user.id).first()
        organizer_id = organizer.id if organizer else user.id
        organizer_name = organizer.name if organizer else "Sarah Chen"

        # Clear existing calendar events for this user to ensure clean state
        db.query(CalendarEvent).filter(CalendarEvent.user_id == user.id).delete()
        db.commit()

        # Dates relative to today
        today = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        
        # 1. 09:30 AM Standup
        standup_start = today.replace(hour=9, minute=30)
        standup_end = today.replace(hour=10, minute=15)
        
        # 2. 02:00 PM - 04:00 PM Protected Deep Work block
        deep_work_start = today.replace(hour=14, minute=0)
        deep_work_end = today.replace(hour=16, minute=0)
        
        # 3. 04:00 PM - 04:45 PM Routine Meeting
        routine_start = today.replace(hour=16, minute=0)
        routine_end = today.replace(hour=16, minute=45)

        # 4. Tomorrow 11:00 AM Meeting
        tomorrow = today + timedelta(days=1)
        tmrw_start = tomorrow.replace(hour=11, minute=0)
        tmrw_end = tomorrow.replace(hour=12, minute=0)

        events = [
            CalendarEvent(
                id=str(uuid.uuid4()),
                user_id=user.id,
                title="Sprint 24 Engineering Standup",
                description="Daily async & sync check-in for active sprint tickets.",
                event_type=EventType.SPRINT_REVIEW,
                priority=EventPriority.P2_MEDIUM,
                status=EventStatus.CONFIRMED,
                start_time=standup_start,
                end_time=standup_end,
                organizer_id=organizer_id,
                project_id=proj_id,
            ),
            CalendarEvent(
                id=str(uuid.uuid4()),
                user_id=user.id,
                title="Protected Deep Work: Apollo Knowledge Core Engine",
                description="Protected focus block per HR Policy HR-POL-2026-08 (Deep Work Guidelines).",
                event_type=EventType.DEEP_WORK,
                priority=EventPriority.P1_HIGH,
                status=EventStatus.CONFIRMED,
                start_time=deep_work_start,
                end_time=deep_work_end,
                organizer_id=user.id,
                project_id=proj_id,
            ),
            CalendarEvent(
                id=str(uuid.uuid4()),
                user_id=user.id,
                title="Routine Weekly Status Update",
                description="Routine weekly progress synchronization.",
                event_type=EventType.MEETING,
                priority=EventPriority.P3_LOW,
                status=EventStatus.CONFIRMED,
                start_time=routine_start,
                end_time=routine_end,
                organizer_id=organizer_id,
                project_id=proj_id,
            ),
            CalendarEvent(
                id=str(uuid.uuid4()),
                user_id=user.id,
                title="Cross-Functional Architecture Review",
                description="Review of tri-database synchronization latency benchmarks.",
                event_type=EventType.MEETING,
                priority=EventPriority.P2_MEDIUM,
                status=EventStatus.CONFIRMED,
                start_time=tmrw_start,
                end_time=tmrw_end,
                organizer_id=organizer_id,
                project_id=proj_id,
            ),
        ]

        for ev in events:
            db.add(ev)
        db.commit()

        print(f"[Seed Calendar] Seeded {len(events)} calendar events for {user.name}.")

        # Incoming conflicting emergency meeting data for simulation
        conflict_scenario = {
            "user_id": user.id,
            "user_name": user.name,
            "title": "Emergency Bug Fix: Neo4j Batch Insertion Lock Triage",
            "description": "Critical regression in Neo4j UNWIND statement causing batch transaction timeout (P0).",
            "event_type": EventType.EMERGENCY_FIX.value,
            "priority": EventPriority.P0_CRITICAL.value,
            "start_time": deep_work_start.isoformat(),
            "end_time": (deep_work_start + timedelta(hours=1)).isoformat(),
            "organizer_name": organizer_name,
            "organizer_id": organizer_id,
            "project_name": "Project Apollo",
            "project_id": proj_id,
        }

        return {
            "status": "success",
            "message": f"Seeded proposal calendar scenario with {len(events)} events.",
            "seeded_user": user.name,
            "incoming_conflict_scenario": conflict_scenario,
        }
    finally:
        if close_at_end:
            db.close()


if __name__ == "__main__":
    print("=== Seeding Proposal Section 8 Calendar Scenario ===")
    res = seed_proposal_calendar_scenario()
    print("Done:", res["message"])
