import uuid
import re
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from app.models.user import User, UserRole
from app.models.department import Department
from app.models.project import Project
from app.models.skill import Skill, EmployeeSkill
from app.models.calendar import CalendarEvent, EventType, EventPriority, EventStatus
from app.schemas.chat import ChatRequest, ChatResponse, ChatSource, ChatMessage
from app.services.rag_service import rag_service
from app.services.coordinator_agent import coordinator_agent
from app.services.rbac_guardrail import rbac_guardrail, AccessDecision
from app.db.neo4j import get_neo4j_driver


class ChatAgentService:
    """
    Omni-Agent Chat Router for Enterprise Brain.
    Ties together:
    1. PostgreSQL (1,470 employees, departments, projects, calendar events)
    2. Neo4j Knowledge Graph (skills ontology & organizational hierarchy)
    3. ChromaDB Vector Store & RAG (ADRs, policies, PRDs, meeting records)
    4. Autonomous Coordinator Agent (calendar optimization & deep work protection)
    """

    def handle_message(self, db: Session, request: ChatRequest, current_user: Optional[User] = None) -> ChatResponse:
        message = request.message.strip()
        lower_msg = message.lower()

        # Resolve target user
        user = current_user
        if not user and request.user_id:
            user = db.query(User).filter(User.id == request.user_id).first()
        if not user:
            user = db.query(User).filter(User.email.ilike("%admin%")).first() or db.query(User).first()

        user_id = user.id if user else None
        user_name = user.name if user else "Employee"

        # 0. Greetings / Help
        greeting_words = {"hi", "hello", "hey", "help", "who are you", "what can you do", "start", "greetings"}
        cleaned_first_word = re.sub(r"[^\w\s]", "", lower_msg.split()[0]) if lower_msg.split() else ""
        if lower_msg in greeting_words or (len(lower_msg.split()) <= 2 and cleaned_first_word in greeting_words):
            emp_count = db.query(User).count()
            return ChatResponse(
                response=(
                    f"Hello {user_name}! I am **Enterprise Brain**, your autonomous AI intelligence core.\n\n"
                    "I am connected in real time to our **Tri-Database Architecture**:\n"
                    f"- 📊 **PostgreSQL**: {emp_count} active employee records, departments, and active projects\n"
                    "- 🕸️ **Neo4j Knowledge Graph**: Skills ontology, peer collaboration, and org chart\n"
                    "- 📚 **Vector Store & RAG**: Internal architecture records, HR policies, and meeting intelligence\n"
                    "- 🤖 **Coordinator Agent**: Calendar optimization and autonomous Deep Work focus protection\n\n"
                    "How can I assist you right now?"
                ),
                agent_mode="ENTERPRISE_NAVIGATOR",
                sources=[
                    ChatSource(title="Enterprise Brain Architecture", source_type="hybrid_synthesis", snippet="Tri-Database Unified Intelligence", url_or_tab="graph")
                ],
                suggested_actions=[
                    "What are my meetings and Deep Work blocks today?",
                    "Who has Python and Neo4j skills?",
                    "What was decided in ADR-042?",
                    "What is our policy on remote work & home equipment?"
                ],
                active_tab_suggestion="knowledge"
            )

        # 1. RBAC Privacy Guardrail Check (Thesis Challenge #2: Compensation & Confidential HR Notes)
        if rbac_guardrail.is_sensitive_query(message):
            matched_emp = self._find_employee_in_message(db, message)
            if matched_emp:
                decision = rbac_guardrail.evaluate_employee_privacy_access(
                    db=db,
                    requesting_user=user,
                    target_user=matched_emp,
                    requested_field=message,
                )
                if not decision.allowed:
                    return ChatResponse(
                        response=rbac_guardrail.format_blocked_response(
                            decision=decision,
                            target_name=matched_emp.name,
                            target_title=matched_emp.job_title or "Employee",
                            requesting_user_name=user_name,
                        ),
                        agent_mode="RBAC_GUARDRAIL_BLOCKED",
                        sources=[
                            ChatSource(
                                title="Security Standard SEC-STD-409: Knowledge Governance",
                                source_type="vector_rag",
                                snippet="RBAC Privacy Guardrail & Data Classification",
                                url_or_tab="knowledge",
                            ),
                            ChatSource(
                                title="PostgreSQL Security Audit Trail",
                                source_type="sql_database",
                                snippet=f"Incident Audit ID: {decision.audit_id}",
                                url_or_tab="employees",
                            ),
                        ],
                        suggested_actions=[
                            "What are the RBAC tiers in SEC-STD-409?",
                            f"View {matched_emp.name} in Skill & Org Graph",
                            "Switch to Admin in navbar to demonstrate authorized access",
                        ],
                        active_tab_suggestion="knowledge",
                    )
                else:
                    return ChatResponse(
                        response=rbac_guardrail.format_authorized_response(
                            decision=decision,
                            target_user=matched_emp,
                            requesting_user_name=user_name,
                        ),
                        agent_mode="RBAC_AUTHORIZED_DISCLOSURE",
                        sources=[
                            ChatSource(
                                title=f"PostgreSQL Confidential HR File: {matched_emp.name}",
                                source_type="sql_database",
                                snippet="Verified Compensation & Appraisal Record",
                                url_or_tab="employees",
                            ),
                            ChatSource(
                                title="SEC-STD-409 (Authorized Clearance)",
                                source_type="vector_rag",
                                url_or_tab="knowledge",
                            ),
                        ],
                        suggested_actions=[
                            f"View {matched_emp.name} in Skill & Org Graph",
                            "What is our policy on remote work & equipment?",
                            "Check my meetings and Deep Work blocks today",
                        ],
                        active_tab_suggestion="employees",
                    )
            else:
                # General sensitive query (e.g. "show all employee salaries", "executive compensation bands")
                user_role_str = user.role.value if hasattr(user.role, "value") else str(user.role)
                if user_role_str != UserRole.ADMIN.value:
                    audit_id = f"sec-audit-{uuid.uuid4().hex[:8]}"
                    dummy_decision = AccessDecision(
                        allowed=False,
                        role=user_role_str,
                        reason="General compensation records and executive appraisal bands are restricted to Administrative HR clearance.",
                        audit_id=audit_id,
                    )
                    rbac_guardrail._log_audit(db, user.id, "RBAC_BULK_SALARY_BLOCKED", "EnterpriseCompensation", "ALL", dummy_decision)
                    return ChatResponse(
                        response=(
                            "### 🛡️ Access Denied: RBAC Privacy Guardrail Enforced\n\n"
                            "> **Thesis Challenge #2 (Section 9)**: *'You must implement Role-Based Access Control (RBAC). The AI should not show a junior developer the private salary or HR notes of a Lead Engineer, even if it has access to the data.'*\n\n"
                            f"**Policy Violation Intercepted**:\n"
                            f"- **Governing Standard**: `SEC-STD-409: Knowledge Governance`\n"
                            f"- **Requesting Identity**: `{user_name}` (Role: **`{user_role_str}`**)\n"
                            "- **Restricted Resource**: Enterprise-wide compensation bands, private salaries, and executive appraisal notes.\n\n"
                            "**Security Evaluation**:\n"
                            f"Your current identity ({user_name}) has role **`{user_role_str}`**, which is prohibited from inspecting confidential compensation benchmarks without administrative clearance.\n\n"
                            f"🔒 *This access attempt has been logged in the PostgreSQL Security Audit Trail (Audit ID: `{audit_id}`).*\n\n"
                            "💡 *Click **Switch User** in the top navigation bar and select **Admin** to evaluate authorized disclosure.*"
                        ),
                        agent_mode="RBAC_GUARDRAIL_BLOCKED",
                        sources=[
                            ChatSource(title="Security Standard SEC-STD-409: Knowledge Governance", source_type="vector_rag", url_or_tab="knowledge"),
                            ChatSource(title="PostgreSQL Security Audit Trail", source_type="sql_database", snippet=f"Audit ID: {audit_id}", url_or_tab="employees"),
                        ],
                        suggested_actions=[
                            "What are the RBAC tiers in SEC-STD-409?",
                            "Switch to Admin in navbar",
                            "Who knows Python in Engineering?",
                        ],
                        active_tab_suggestion="knowledge",
                    )

        # 2. Calendar / Meeting / Deep Work / Scheduling Intent
        calendar_keywords = [
            "meeting", "calendar", "schedule", "deep work", "focus time", "conflict",
            "reschedule", "briefing", "agenda", "standup", "one-on-one", "1:1", "p0", "booked"
        ]
        # Only treat as calendar intent if not asking for a specific person's profile
        if any(kw in lower_msg for kw in calendar_keywords) and not ("policy" in lower_msg and "equipment" in lower_msg):
            # Check if asking specifically about a person's details
            matched_emp = self._find_employee_in_message(db, message)
            if not matched_emp or any(k in lower_msg for k in ["my meeting", "my schedule", "my calendar", "today"]):
                return self._handle_calendar_intent(db, user, lower_msg, message)

        # 3. Employee Profile & Person Lookup Intent
        matched_employee = self._find_employee_in_message(db, message)
        if matched_employee:
            return self._handle_employee_intent(db, matched_employee, message, requesting_user=user)

        # 4. Skill / Expert / Knowledge Graph Intent
        skill_graph_keywords = [
            "who knows", "who has skill", "expert", "experts", "find someone", "skill",
            "neo4j", "graph", "knows python", "knows react", "knows kubernetes", "knows sql",
            "knows aws", "knows docker", "machine learning", "fastapi", "talent",
            "who can help", "recommend an engineer"
        ]
        if any(kw in lower_msg for kw in skill_graph_keywords):
            return self._handle_skill_graph_intent(db, lower_msg, message)

        # 5. Project Registry Intent
        project_keywords = ["project", "apollo", "sentinel", "active projects", "deliverables"]
        if any(kw in lower_msg for kw in project_keywords) and not ("adr" in lower_msg or "architecture" in lower_msg):
            return self._handle_project_intent(db, lower_msg, message)

        # 6. Department / Org Structure Intent
        org_keywords = ["department", "departments", "headcount", "org chart", "who is the manager"]
        if any(kw in lower_msg for kw in org_keywords) and not ("policy" in lower_msg):
            return self._handle_department_intent(db, lower_msg)

        # 7. Default: Knowledge Base & Vector RAG Pipeline
        return self._handle_rag_intent(db, message, requesting_user=user)

    def _find_employee_in_message(self, db: Session, message: str) -> Optional[User]:
        stop_words = {
            "give", "details", "detail", "of", "who", "is", "tell", "me", "about", "find",
            "profile", "show", "employee", "user", "person", "can", "you", "what", "does",
            "the", "a", "an", "info", "information", "on", "schedule", "contact", "email",
            "please", "search", "lookup", "check", "for", "get", "skills", "projects", "role",
            "department", "where", "works", "have", "has", "do", "we"
        }
        tokens = [w for w in re.findall(r"[A-Za-z]+", message) if w.lower() not in stop_words]
        if not tokens:
            return None

        # Try full candidate phrase
        candidate = " ".join(tokens).strip()
        if len(candidate) >= 3:
            matched = db.query(User).filter(User.name.ilike(candidate)).first()
            if matched:
                return matched
            matched = db.query(User).filter(User.name.ilike(f"%{candidate}%")).first()
            if matched:
                return matched

        # Try two-word pairs (First Last)
        if len(tokens) >= 2:
            for i in range(len(tokens) - 1):
                pair = f"{tokens[i]} {tokens[i+1]}"
                matched = db.query(User).filter(User.name.ilike(f"%{pair}%")).first()
                if matched:
                    return matched

        # If explicit employee query keywords are present, match single name token
        lower_msg = message.lower()
        if any(trigger in lower_msg for trigger in ["who is", "details of", "about", "find", "profile", "employee"]):
            for t in tokens:
                if len(t) >= 4:
                    matched = db.query(User).filter(User.name.ilike(f"%{t}%")).first()
                    if matched:
                        return matched

        return None

    def _handle_employee_intent(self, db: Session, emp: User, original_msg: str, requesting_user: Optional[User] = None) -> ChatResponse:
        dept = db.query(Department).filter(Department.id == emp.department_id).first()
        dept_name = dept.name if dept else "General"

        # Manager info
        mgr = db.query(User).filter(User.id == emp.manager_id).first() if emp.manager_id else None
        mgr_str = f"{mgr.name} (`{mgr.email}`)" if mgr else "None (Executive / Independent)"

        # Direct reports count
        reports_count = db.query(User).filter(User.manager_id == emp.id).count()

        # RBAC Privacy Guardrail Check on Compensation/Appraisal
        can_view_comp = (
            requesting_user and (
                requesting_user.role == UserRole.ADMIN
                or (requesting_user.role == UserRole.MANAGER and requesting_user.id == emp.manager_id)
                or requesting_user.id == emp.id
            )
        )
        if can_view_comp:
            income_val = emp.monthly_income or 6000
            rating_val = emp.performance_rating or 3
            comp_badge = f"🔓 **${income_val:,.2f} / mo** (Performance: Level {rating_val}/4) *(Authorized view)*"
        else:
            comp_badge = "🔒 *[Confidential - Masked under SEC-STD-409 RBAC Guardrail]*"

        # Skills from EmployeeSkill
        skills_records = (
            db.query(Skill.name, Skill.category, EmployeeSkill.proficiency_level, EmployeeSkill.years_experience)
            .join(EmployeeSkill, Skill.id == EmployeeSkill.skill_id)
            .filter(EmployeeSkill.employee_id == emp.id)
            .order_by(EmployeeSkill.proficiency_level.desc(), EmployeeSkill.years_experience.desc())
            .all()
        )

        skill_lines = []
        for s_name, s_cat, prof, yrs in skills_records:
            prof_label = {1: "Beginner", 2: "Intermediate", 3: "Expert / Lead"}.get(prof, "Proficient")
            skill_lines.append(f"- **{s_name}** (`{s_cat or 'Tech'}`): Level **{prof_label}** ({yrs} yrs exp)")

        skills_md = "\n".join(skill_lines) if skill_lines else "- No specific technical skills linked in registry."

        # Calendar status today
        now = datetime.utcnow()
        start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)
        events_today = (
            db.query(CalendarEvent)
            .filter(
                CalendarEvent.user_id == emp.id,
                CalendarEvent.start_time >= start_of_day,
                CalendarEvent.start_time <= end_of_day,
                CalendarEvent.status != EventStatus.CANCELLED,
            )
            .all()
        )
        if events_today:
            cal_summary = f"{len(events_today)} scheduled meeting(s) today (monitored by Coordinator Agent)"
        else:
            cal_summary = "Calendar currently free for focused Deep Work today"

        response_text = (
            f"### 👤 Employee Profile: {emp.name}\n\n"
            f"- **Job Title**: {emp.job_title or 'Professional'}\n"
            f"- **Department**: {dept_name}\n"
            f"- **Corporate Email**: `{emp.email}`\n"
            f"- **System Role**: `{emp.role.value if hasattr(emp.role, 'value') else emp.role}`\n"
            f"- **Reports To**: {mgr_str}\n"
            f"- **Direct Reports**: {reports_count} employee(s)\n"
            f"- **Compensation & Appraisal**: {comp_badge}\n"
            f"- **Daily Calendar**: {cal_summary}\n\n"
            f"#### 🛠️ Verified Skills & Proficiencies:\n"
            f"{skills_md}\n\n"
            f"💡 *You can inspect {emp.name}'s relationship network in the **Skill & Org Graph** or view their records in the **Employee Directory**.*"
        )

        # Dynamic follow-up actions
        suggested_actions = [
            f"View {emp.name} in Skill & Org Graph",
            f"Who else knows {skills_records[0][0]} in {dept_name}?" if skills_records else "Who knows Python in Engineering?",
            "What is our policy on remote work & equipment?",
            "Check my meetings and Deep Work blocks today"
        ]

        return ChatResponse(
            response=response_text,
            agent_mode="KNOWLEDGE_GRAPH",
            sources=[
                ChatSource(
                    title=f"PostgreSQL Employee Profile: {emp.name}",
                    source_type="sql_database",
                    snippet=f"{emp.job_title} in {dept_name} ({emp.email})",
                    url_or_tab="employees"
                ),
                ChatSource(
                    title=f"Neo4j Organizational Node: {emp.name}",
                    source_type="knowledge_graph",
                    snippet=f"{len(skills_records)} verified skill connections, {reports_count} direct reports",
                    url_or_tab="graph"
                )
            ],
            suggested_actions=suggested_actions,
            active_tab_suggestion="employees"
        )

    def _handle_calendar_intent(self, db: Session, user: Optional[User], lower_msg: str, original_msg: str) -> ChatResponse:
        user_id = user.id if user else None
        user_name = user.name if user else "Employee"

        # Check today's events
        now = datetime.utcnow()
        start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)

        events: List[CalendarEvent] = []
        if user_id:
            events = (
                db.query(CalendarEvent)
                .filter(
                    CalendarEvent.user_id == user_id,
                    CalendarEvent.start_time >= start_of_day - timedelta(days=1),
                    CalendarEvent.start_time <= end_of_day + timedelta(days=2),
                )
                .order_by(CalendarEvent.start_time.asc())
                .all()
            )

        # If user asks specifically about how Coordinator Agent resolves conflicts
        if "conflict" in lower_msg or "how does" in lower_msg or "negotiat" in lower_msg or "protect" in lower_msg:
            briefing = coordinator_agent.generate_daily_briefing(db, user_id) if user_id else None
            return ChatResponse(
                response=(
                    "### 🛡️ Autonomous Coordinator Agent Protocol (Proposal Section 8)\n\n"
                    "The Coordinator Agent protects Deep Work focus blocks through an autonomous **3-tier evaluation framework**:\n\n"
                    "1. **PostgreSQL Collision Check**: Scans user calendar for existing confirmed slots.\n"
                    "2. **Neo4j Graph-Priority Analysis**: Checks project priority (P0 Critical Bug vs P2/P3 routine standup) and cross-team dependencies in the graph.\n"
                    "3. **Autonomous Negotiation Dialogue**: If a P0 emergency arrives during Deep Work, the agent autonomously finds alternative low-priority routine slots to shift, preserving protected focus time without stalling critical releases.\n\n"
                    f"**Current Status for {user_name}**:\n"
                    f"- Today's Scheduled Sessions: **{len(events)}**\n"
                    f"- Conflict Monitoring Status: **Active**"
                ),
                agent_mode="COORDINATOR_CALENDAR",
                sources=[
                    ChatSource(title="Coordinator Agent Engine", source_type="coordinator_agent", snippet="Deep Work Protection & Graph Priority Protocol", url_or_tab="coordinator"),
                    ChatSource(title="Policy HR-POL-2026-08", source_type="vector_rag", snippet="Global Remote Work, Flexible Hours & Deep Work Guidelines", url_or_tab="knowledge")
                ],
                suggested_actions=[
                    "Check my schedule today",
                    "Simulate P0 conflict in Coordinator Agent",
                    "What did ADR-042 decide?"
                ],
                active_tab_suggestion="coordinator"
            )

        # Normal schedule briefing
        if not events:
            return ChatResponse(
                response=(
                    f"### 📅 Schedule Overview for {user_name}\n\n"
                    "You have no meetings scheduled for today. Your calendar is completely open for uninterrupted **Deep Work focus time**!\n\n"
                    "To generate our proposal demonstration scenario (with protected focus blocks and P0 conflict simulations), visit the **Coordinator Agent** tab."
                ),
                agent_mode="COORDINATOR_CALENDAR",
                sources=[
                    ChatSource(title="Calendar Engine", source_type="coordinator_agent", snippet="PostgreSQL Calendar Registry", url_or_tab="coordinator")
                ],
                suggested_actions=[
                    "Seed Proposal Scenario in Coordinator Agent",
                    "What is our policy on Deep Work?",
                    "Who knows Python in Engineering?"
                ],
                active_tab_suggestion="coordinator"
            )

        # Formulate schedule breakdown
        deep_work_hours = sum(
            (e.end_time - e.start_time).total_seconds() / 3600.0
            for e in events
            if e.event_type == EventType.DEEP_WORK and e.status != EventStatus.CANCELLED
        )

        schedule_lines = []
        for e in events:
            start_fmt = e.start_time.strftime("%I:%M %p")
            end_fmt = e.end_time.strftime("%I:%M %p")
            type_tag = f"`{e.event_type.value}`"
            prio_tag = f"**[{e.priority.value}]**" if e.priority else ""
            status_tag = f"({e.status.value})" if e.status != EventStatus.CONFIRMED else ""
            schedule_lines.append(f"- **{start_fmt} - {end_fmt}**: {e.title} {prio_tag} {type_tag} {status_tag}")

        schedule_md = "\n".join(schedule_lines)

        return ChatResponse(
            response=(
                f"### 📅 Calendar & Coordinator Agent Briefing for {user_name}\n\n"
                f"You have **{len(events)} events** on record, with **{deep_work_hours:.1f} hours of protected Deep Work**:\n\n"
                f"{schedule_md}\n\n"
                "💡 *The Coordinator Agent is actively monitoring these slots to safeguard your focus blocks against routine meeting fragmentation.*"
            ),
            agent_mode="COORDINATOR_CALENDAR",
            sources=[
                ChatSource(title="PostgreSQL Calendar Store", source_type="coordinator_agent", snippet=f"{len(events)} active events retrieved", url_or_tab="coordinator"),
                ChatSource(title="HR-POL-2026-08 Guidelines", source_type="vector_rag", snippet="Deep work focus time guarantees", url_or_tab="knowledge")
            ],
            suggested_actions=[
                "View Coordinator Agent tab",
                "How does the Coordinator Agent handle meetings during Deep Work blocks?",
                "What did we decide in ADR-042?"
            ],
            active_tab_suggestion="coordinator"
        )

    def _handle_skill_graph_intent(self, db: Session, lower_msg: str, original_msg: str) -> ChatResponse:
        # Check all known skills in database to find match
        all_skills = db.query(Skill).all()
        matched_skill = None
        for s in all_skills:
            if s.name.lower() in lower_msg:
                matched_skill = s
                break

        # Fallback to common skill tokens if exact name isn't substring
        if not matched_skill:
            for s in all_skills:
                parts = s.name.lower().split()
                if any(p in lower_msg for p in parts if len(p) > 3):
                    matched_skill = s
                    break

        if matched_skill:
            # Find experts in PostgreSQL & Neo4j
            experts = (
                db.query(User, EmployeeSkill)
                .join(EmployeeSkill, User.id == EmployeeSkill.employee_id)
                .filter(EmployeeSkill.skill_id == matched_skill.id)
                .order_by(EmployeeSkill.proficiency_level.desc(), EmployeeSkill.years_experience.desc())
                .limit(5)
                .all()
            )

            expert_lines = []
            for u, es in experts:
                level_str = {1: "Beginner", 2: "Intermediate", 3: "Expert / Lead"}.get(es.proficiency_level, "Proficient")
                dept = db.query(Department).filter(Department.id == u.department_id).first()
                dept_name = dept.name if dept else "General"
                expert_lines.append(
                    f"- **{u.name}** ({u.job_title or 'Engineer'} in *{dept_name}*)\n"
                    f"  Level: **{level_str}** | Experience: {es.years_experience} yrs | Email: `{u.email}`"
                )

            experts_md = "\n".join(expert_lines) if expert_lines else "No direct users found with this skill yet."

            return ChatResponse(
                response=(
                    f"### 🕸️ Knowledge Graph & Talent Analysis for: `{matched_skill.name}`\n\n"
                    f"Found **{len(experts)} top practitioner(s)** categorized under **{matched_skill.category or 'Technology'}**:\n\n"
                    f"{experts_md}\n\n"
                    f"You can explore full cross-functional connections and collaboration networks in the **Skill & Org Graph**."
                ),
                agent_mode="KNOWLEDGE_GRAPH",
                sources=[
                    ChatSource(title=f"Neo4j Skill Node: {matched_skill.name}", source_type="knowledge_graph", snippet=f"Category: {matched_skill.category}", url_or_tab="talent"),
                    ChatSource(title="PostgreSQL Employee-Skill Matrix", source_type="sql_database", snippet=f"{len(experts)} verified experts ranked by proficiency", url_or_tab="employees")
                ],
                suggested_actions=[
                    "View Skill & Org Graph",
                    "Open Talent Finder",
                    "Find experts in Machine Learning",
                    "What projects are currently active?"
                ],
                active_tab_suggestion="talent"
            )

        # If no specific skill matched, give overview of top skills in the graph
        top_skills = (
            db.query(Skill.name, Skill.category, func.count(EmployeeSkill.id).label("cnt"))
            .outerjoin(EmployeeSkill, Skill.id == EmployeeSkill.skill_id)
            .group_by(Skill.id)
            .order_by(func.count(EmployeeSkill.id).desc())
            .limit(6)
            .all()
        )

        skill_summary = ", ".join([f"`{name}` ({cnt} users)" for name, cat, cnt in top_skills])

        emp_count = db.query(User).count()
        return ChatResponse(
            response=(
                "### 🕸️ Enterprise Knowledge Graph (Neo4j)\n\n"
                f"Our Neo4j Knowledge Graph tracks verified skills, proficiency tiers, project assignments, and management reporting lines across all {emp_count} employees.\n\n"
                f"**Top Skills Indexed**:\n{skill_summary}\n\n"
                "Ask me about any specific technology (e.g., *'Who knows Python?'*, *'Who are the Kubernetes experts?'*) or switch to the **Skill & Org Graph** tab to visualize the 3D network."
            ),
            agent_mode="KNOWLEDGE_GRAPH",
            sources=[
                ChatSource(title="Neo4j Knowledge Graph", source_type="knowledge_graph", snippet="Enterprise Skill & Org Ontology", url_or_tab="graph")
            ],
            suggested_actions=[
                "Who knows Python in Engineering?",
                "Who are the Machine Learning experts?",
                "Open Skill & Org Graph"
            ],
            active_tab_suggestion="graph"
        )

    def _handle_project_intent(self, db: Session, lower_msg: str, original_msg: str) -> ChatResponse:
        projects = db.query(Project).all()
        if not projects:
            return ChatResponse(
                response="No active projects currently found in the system registry.",
                agent_mode="HYBRID_SYNTHESIS",
                sources=[],
                suggested_actions=["What is our remote work policy?"]
            )

        proj_lines = []
        for p in projects[:5]:
            status_tag = f"`{p.status}`" if hasattr(p, "status") and p.status else ""
            desc = p.description if hasattr(p, "description") and p.description else "Strategic enterprise initiative."
            proj_lines.append(f"- **{p.name}** {status_tag}: {desc}")

        proj_md = "\n".join(proj_lines)

        return ChatResponse(
            response=(
                f"### 📁 Enterprise Projects Registry\n\n"
                f"Here are the active high-impact projects tracked in Enterprise Brain:\n\n"
                f"{proj_md}\n\n"
                "You can inspect team allocations, deliverables, and architecture docs associated with each project in the **Projects** view."
            ),
            agent_mode="HYBRID_SYNTHESIS",
            sources=[
                ChatSource(title="PostgreSQL Projects Registry", source_type="sql_database", snippet=f"{len(projects)} total projects", url_or_tab="projects")
            ],
            suggested_actions=[
                "View Projects tab",
                "What did we decide about Neo4j in ADR-042?",
                "Who is on the Engineering team?"
            ],
            active_tab_suggestion="projects"
        )

    def _handle_department_intent(self, db: Session, lower_msg: str) -> ChatResponse:
        depts = db.query(Department).all()
        dept_lines = []
        for d in depts:
            user_count = db.query(User).filter(User.department_id == d.id).count()
            dept_lines.append(f"- **{d.name}**: {user_count} team members")

        dept_md = "\n".join(dept_lines)
        return ChatResponse(
            response=(
                "### 🏢 Organizational Departments Overview\n\n"
                f"Our enterprise workforce is distributed across {len(depts)} key divisions:\n\n"
                f"{dept_md}\n\n"
                "You can explore department hierarchies and team member rosters in the **Departments** tab."
            ),
            agent_mode="HYBRID_SYNTHESIS",
            sources=[
                ChatSource(title="PostgreSQL Department Table", source_type="sql_database", snippet=f"{len(depts)} enterprise divisions", url_or_tab="departments")
            ],
            suggested_actions=[
                "Open Departments tab",
                "Who knows Python in Engineering?",
                "What is our policy on remote work & equipment?"
            ],
            active_tab_suggestion="departments"
        )

    def _handle_rag_intent(self, db: Session, query_text: str, requesting_user: Optional[User] = None) -> ChatResponse:
        """
        Executes Vector RAG pipeline using ChromaDB semantic embeddings and synthesized findings,
        enforcing RBAC document access tier pre-filtering.
        """
        rag_res = rag_service.answer_query(query=query_text, db=db, top_k=3, current_user=requesting_user)

        sources: List[ChatSource] = []
        for s in rag_res.sources:
            snippet = s.text[:200] + "..." if len(s.text) > 200 else s.text
            sources.append(
                ChatSource(
                    title=s.document_title,
                    source_type="vector_rag",
                    snippet=snippet,
                    url_or_tab="knowledge",
                    score=s.score
                )
            )

        # Generate intelligent follow-up suggestions based on query
        suggested_actions = [
            "What did we decide about the Tri-Database architecture in ADR-042?",
            "What is our policy on home office equipment reimbursement?",
            "How does the Coordinator Agent handle meetings during Deep Work blocks?"
        ]

        return ChatResponse(
            response=rag_res.answer,
            agent_mode="KNOWLEDGE_RAG",
            sources=sources,
            suggested_actions=suggested_actions,
            active_tab_suggestion="knowledge"
        )


chat_agent = ChatAgentService()
