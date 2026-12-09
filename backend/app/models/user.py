import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, Enum as SAEnum, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from app.db.session import Base


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    EMPLOYEE = "EMPLOYEE"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole), default=UserRole.EMPLOYEE, nullable=False)
    job_title: Mapped[str | None] = mapped_column(String(150), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    department_id: Mapped[str | None] = mapped_column(String, ForeignKey("departments.id"), nullable=True)
    manager_id: Mapped[str | None] = mapped_column(String, ForeignKey("users.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Sensitive HR Fields (Governed by RBAC Privacy Guardrails - Thesis Challenge #2)
    monthly_income: Mapped[int | None] = mapped_column(Integer, nullable=True)  # Confidential salary
    performance_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-4 scale
    attrition_risk: Mapped[str | None] = mapped_column(String(50), nullable=True)  # Low/Medium/High
    hr_notes: Mapped[str | None] = mapped_column(Text, nullable=True)  # Private managerial appraisal notes

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    department: Mapped["Department | None"] = relationship("Department", back_populates="employees", foreign_keys=[department_id])
    manager: Mapped["User | None"] = relationship("User", remote_side="User.id", foreign_keys=[manager_id])
    direct_reports: Mapped[list["User"]] = relationship("User", foreign_keys=[manager_id], back_populates="manager", overlaps="manager")
    skills: Mapped[list["EmployeeSkill"]] = relationship("EmployeeSkill", back_populates="employee", cascade="all, delete-orphan")
    projects: Mapped[list["EmployeeProject"]] = relationship("EmployeeProject", back_populates="employee", cascade="all, delete-orphan")
    audit_logs: Mapped[list["AuditLog"]] = relationship("AuditLog", back_populates="user", cascade="all, delete-orphan")
