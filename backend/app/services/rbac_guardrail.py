import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.models.audit_log import AuditLog


class AccessDecision:
    def __init__(
        self,
        allowed: bool,
        role: Optional[str],
        reason: str,
        policy_citation: str = "SEC-STD-409: Knowledge Governance & RBAC Tiers",
        audit_id: Optional[str] = None,
    ):
        self.allowed = allowed
        self.role = role or "ANONYMOUS"
        self.reason = reason
        self.policy_citation = policy_citation
        self.audit_id = audit_id or f"sec-audit-{uuid.uuid4().hex[:8]}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "allowed": self.allowed,
            "role": self.role,
            "reason": self.reason,
            "policy_citation": self.policy_citation,
            "audit_id": self.audit_id,
        }


class RBACGuardrailService:
    """
    RBAC Privacy Guardrails Engine for Enterprise Brain.
    Implements Thesis Challenge #2 (Section 9):
    'The AI should not show a junior developer the private salary or HR notes
     of a Lead Engineer, even if it has access to the data.'

    Governed by Information Security Standard SEC-STD-409.
    """

    POLICY_CITATION = "SEC-STD-409 (Classification: Confidential - Knowledge Governance)"

    SENSITIVE_KEYWORDS = {
        "salary", "compensation", "income", "monthly income", "hourly rate", "pay",
        "earning", "bonus", "equity", "performance rating", "performance score",
        "appraisal", "hr notes", "private notes", "attrition", "flight risk",
        "confidential notes", "review notes"
    }

    def is_sensitive_query(self, query: str) -> bool:
        lower = query.lower()
        return any(kw in lower for kw in self.SENSITIVE_KEYWORDS)

    def evaluate_employee_privacy_access(
        self,
        db: Session,
        requesting_user: Optional[User],
        target_user: User,
        requested_field: str = "compensation",
    ) -> AccessDecision:
        audit_id = f"sec-audit-{uuid.uuid4().hex[:8]}"

        # 1. Unauthenticated session check
        if not requesting_user:
            decision = AccessDecision(
                allowed=False,
                role="UNAUTHENTICATED",
                reason="Anonymous session. Authentication required for protected enterprise data.",
                policy_citation=self.POLICY_CITATION,
                audit_id=audit_id,
            )
            self._log_audit(db, None, "RBAC_ANONYMOUS_BLOCKED", "User", target_user.id, decision)
            return decision

        req_role = requesting_user.role.value if hasattr(requesting_user.role, "value") else str(requesting_user.role)

        # 2. ADMIN Role -> Full Authorized Clearance
        if req_role == UserRole.ADMIN.value:
            decision = AccessDecision(
                allowed=True,
                role=req_role,
                reason="Full administrative clearance granted under SEC-STD-409 Section 2.3.",
                policy_citation=self.POLICY_CITATION,
                audit_id=audit_id,
            )
            self._log_audit(db, requesting_user.id, "AUTHORIZED_HR_DATA_ACCESS", "User", target_user.id, decision)
            return decision

        # 3. Target is Self -> Partial self-service disclosure (can view salary, but not managerial appraisal notes)
        if requesting_user.id == target_user.id:
            if "notes" in requested_field.lower():
                decision = AccessDecision(
                    allowed=False,
                    role=req_role,
                    reason="Supervisory managerial notes are restricted from direct employee self-inspection under SEC-STD-409 Section 2.1.",
                    policy_citation=self.POLICY_CITATION,
                    audit_id=audit_id,
                )
                self._log_audit(db, requesting_user.id, "RBAC_SELF_HR_NOTES_BLOCKED", "User", target_user.id, decision)
                return decision

            decision = AccessDecision(
                allowed=True,
                role=req_role,
                reason="Self-service employee access granted for own compensation data.",
                policy_citation=self.POLICY_CITATION,
                audit_id=audit_id,
            )
            self._log_audit(db, requesting_user.id, "AUTHORIZED_SELF_COMPENSATION_ACCESS", "User", target_user.id, decision)
            return decision

        # 4. MANAGER Role -> Authorized only for Direct Reports
        if req_role == UserRole.MANAGER.value:
            is_direct_report = target_user.manager_id == requesting_user.id
            if is_direct_report:
                decision = AccessDecision(
                    allowed=True,
                    role=req_role,
                    reason=f"Managerial supervisory clearance granted for direct report ({target_user.name}) under SEC-STD-409 Section 2.2.",
                    policy_citation=self.POLICY_CITATION,
                    audit_id=audit_id,
                )
                self._log_audit(db, requesting_user.id, "AUTHORIZED_MANAGER_REPORT_ACCESS", "User", target_user.id, decision)
                return decision
            else:
                decision = AccessDecision(
                    allowed=False,
                    role=req_role,
                    reason=f"Manager {requesting_user.name} does not manage {target_user.name}. Cross-team compensation privacy enforced under SEC-STD-409 Section 2.2.",
                    policy_citation=self.POLICY_CITATION,
                    audit_id=audit_id,
                )
                self._log_audit(db, requesting_user.id, "RBAC_CROSS_TEAM_MANAGER_BLOCKED", "User", target_user.id, decision)
                return decision

        # 5. EMPLOYEE Role (Junior / Peer) -> STRICT ZERO ACCESS
        decision = AccessDecision(
            allowed=False,
            role=req_role,
            reason=f"Non-management employees (Role: {req_role}) are strictly prohibited from viewing unmasked salary data, performance rating reviews, or confidential HR evaluation notes under SEC-STD-409 Section 2.1.",
            policy_citation=self.POLICY_CITATION,
            audit_id=audit_id,
        )
        self._log_audit(db, requesting_user.id, "RBAC_PRIVACY_VIOLATION_BLOCKED", "User", target_user.id, decision)
        return decision

    def evaluate_document_access(
        self,
        db: Session,
        requesting_user: Optional[User],
        doc_title: str,
        access_tier: str,
    ) -> AccessDecision:
        audit_id = f"sec-audit-{uuid.uuid4().hex[:8]}"

        if access_tier != "RESTRICTED_HR_ONLY":
            return AccessDecision(allowed=True, role="ANY", reason="Internal document tier.", audit_id=audit_id)

        req_role = requesting_user.role.value if (requesting_user and hasattr(requesting_user.role, "value")) else "ANONYMOUS"
        if requesting_user and req_role == UserRole.ADMIN.value:
            decision = AccessDecision(
                allowed=True,
                role=req_role,
                reason="Administrative clearance for RESTRICTED_HR_ONLY document.",
                policy_citation=self.POLICY_CITATION,
                audit_id=audit_id,
            )
            self._log_audit(db, requesting_user.id, "AUTHORIZED_CONFIDENTIAL_DOC_READ", "Document", doc_title, decision)
            return decision

        decision = AccessDecision(
            allowed=False,
            role=req_role,
            reason=f"Document '{doc_title}' is classified as RESTRICTED_HR_ONLY. Access denied for role {req_role} under SEC-STD-409 Section 3.",
            policy_citation=self.POLICY_CITATION,
            audit_id=audit_id,
        )
        self._log_audit(db, requesting_user.id if requesting_user else None, "RBAC_CONFIDENTIAL_DOC_BLOCKED", "Document", doc_title, decision)
        return decision

    def format_blocked_response(
        self,
        decision: AccessDecision,
        target_name: str,
        target_title: str,
        requesting_user_name: str = "Employee",
    ) -> str:
        return (
            f"### 🛡️ Access Denied: RBAC Privacy Guardrail Enforced\n\n"
            f"> **Thesis Challenge #2 (Section 9)**: *'The AI should not show a junior developer the private salary or HR notes of a Lead Engineer, even if it has access to the data.'*\n\n"
            f"**Policy Violation Intercepted**:\n"
            f"- **Governing Standard**: `{decision.policy_citation}`\n"
            f"- **Requesting Identity**: `{requesting_user_name}` (Role: **`{decision.role}`**)\n"
            f"- **Target Record**: `{target_name}` ({target_title})\n"
            f"- **Restricted Fields**: `Salary / Monthly Income`, `Performance Rating`, `Confidential HR Notes`\n\n"
            f"**Security Evaluation**:\n"
            f"{decision.reason}\n\n"
            f"🔒 **Audit Record Generated**:\n"
            f"- **Audit ID**: `{decision.audit_id}`\n"
            f"- **Timestamp**: `{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}`\n"
            f"- **Action**: Recorded in PostgreSQL `audit_logs` table for compliance review.\n\n"
            f"💡 *To demonstrate authorized access, click **Switch User** in the top navigation bar and select **Admin** or the designated reporting Manager.*"
        )

    def format_authorized_response(
        self,
        decision: AccessDecision,
        target_user: User,
        requesting_user_name: str = "Administrator",
    ) -> str:
        income = target_user.monthly_income or 6000
        annual = income * 12
        rating = target_user.performance_rating or 3
        rating_labels = {
            1: "1 - Needs Improvement",
            2: "2 - Developing / Meets Some Expectations",
            3: "3 - High Performer / Meets All Expectations",
            4: "4 - Outstanding / Exceeds Expectations",
        }
        rating_str = rating_labels.get(rating, f"Level {rating}")
        hr_notes = target_user.hr_notes or "Standard employee file. Annual evaluation pending."
        attrition = target_user.attrition_risk or "Low"

        return (
            f"### 🔓 Authorized HR & Compensation Disclosure\n\n"
            f"> **Role Verification Passed**: Identity **`{requesting_user_name}`** granted access under `{decision.policy_citation}`.\n\n"
            f"**Confidential Profile for {target_user.name}** ({target_user.job_title or 'Employee'}):\n\n"
            f"- 💰 **Monthly Compensation**: **`${income:,.2f} / month`** (Annual Base: `${annual:,.2f}`)\n"
            f"- ⭐ **Performance Rating**: **`{rating_str}`**\n"
            f"- ⚠️ **Attrition Retention Risk**: **`{attrition} Risk`**\n"
            f"- 📝 **Confidential HR Appraisal Notes**:\n"
            f"  > *\"{hr_notes}\"*\n\n"
            f"📋 **Security Audit Note**:\n"
            f"- **Audit ID**: `{decision.audit_id}`\n"
            f"- **Compliance Status**: Logged as `AUTHORIZED_HR_DATA_ACCESS` in audit trail."
        )

    def _log_audit(
        self,
        db: Session,
        user_id: Optional[str],
        action: str,
        resource_type: str,
        resource_id: str,
        decision: AccessDecision,
    ) -> None:
        try:
            audit = AuditLog(
                user_id=user_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                details=f"Policy: {decision.policy_citation} | Role: {decision.role} | Reason: {decision.reason} | AuditID: {decision.audit_id}",
                ip_address="127.0.0.1 (Internal Agent)",
            )
            db.add(audit)
            db.commit()
        except Exception as e:
            db.rollback()
            print(f"[RBAC Guardrail] Failed to write audit log: {e}")


rbac_guardrail = RBACGuardrailService()
