"""The 15 ResolveIQ tables. All use InnoDB and utf8mb4."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, Enum, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, utcnow

ROLES = ("employee", "engineer", "admin")
CATEGORIES = ("Hardware", "Software", "Network", "Account Access", "Email", "Security", "Printer")
PRIORITIES = ("low", "medium", "high", "critical")
STATUSES = ("open", "in_progress", "pending", "resolved", "closed")
ACTIVE_STATUSES = ("open", "in_progress", "pending")

MYSQL = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_0900_ai_ci"}

Category = Enum(*CATEGORIES, name="category")
Priority = Enum(*PRIORITIES, name="priority")
Status = Enum(*STATUSES, name="status")


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = MYSQL

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (Index(None, "role", "is_active"), MYSQL)

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(190), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(Enum(*ROLES, name="role"), default="employee")
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"))
    skills: Mapped[list] = mapped_column(JSON, default=list)  # categories an engineer handles
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    department: Mapped[Department | None] = relationship()


class SlaPolicy(Base):
    __tablename__ = "sla_policies"
    __table_args__ = MYSQL

    id: Mapped[int] = mapped_column(primary_key=True)
    priority: Mapped[str] = mapped_column(Priority, unique=True)
    response_minutes: Mapped[int]
    resolution_minutes: Mapped[int]


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        Index(None, "status", "due_at"),  # SLA checks
        Index(None, "engineer_id", "status"),  # engineer workload
        Index(None, "employee_id", "created_at"),  # "my tickets"
        Index(None, "category"),
        Index(None, "priority"),
        Index(None, "created_at"),
        MYSQL,
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Category)
    priority: Mapped[str] = mapped_column(Priority)
    status: Mapped[str] = mapped_column(Status, default="open")
    employee_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    engineer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"))
    resolution: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime] = mapped_column(DateTime)
    first_response_at: Mapped[datetime | None] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    sla_breached: Mapped[bool] = mapped_column(Boolean, default=False)
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    employee: Mapped[User] = relationship(foreign_keys=[employee_id])
    engineer: Mapped[User | None] = relationship(foreign_keys=[engineer_id])
    department: Mapped[Department | None] = relationship()

    @property
    def number(self) -> str:
        return f"RIQ-{self.id:05d}"


class TicketComment(Base):
    __tablename__ = "ticket_comments"
    __table_args__ = MYSQL

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    body: Mapped[str] = mapped_column(Text)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User] = relationship()


class TicketEvent(Base):
    """Timeline of a ticket. user_id is NULL when the system acted."""

    __tablename__ = "ticket_events"
    __table_args__ = MYSQL

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(40))
    old_value: Mapped[str | None] = mapped_column(String(255))
    new_value: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User | None] = relationship()


class AiPrediction(Base):
    __tablename__ = "ai_predictions"
    __table_args__ = MYSQL

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"), unique=True)
    predicted_category: Mapped[str] = mapped_column(Category)
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4))
    predicted_priority: Mapped[str] = mapped_column(Priority)
    priority_reason: Mapped[str] = mapped_column(String(255))
    confirmed_category: Mapped[str | None] = mapped_column(Category)  # set by a human
    model_version: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AiRecommendation(Base):
    """AI suggestions stay 'pending' until a human approves or rejects them."""

    __tablename__ = "ai_recommendations"
    __table_args__ = (Index(None, "status", "kind"), MYSQL)

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Enum("solution", "assignment", name="recommendation_kind"))
    content: Mapped[str] = mapped_column(Text)
    details: Mapped[list] = mapped_column(JSON, default=list)  # citations or engineer scores
    engineer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    mode: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(
        Enum("pending", "approved", "rejected", name="recommendation_status"), default="pending"
    )
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    engineer: Mapped[User | None] = relationship(foreign_keys=[engineer_id])


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = MYSQL

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    file_name: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(64), unique=True)
    file_type: Mapped[str] = mapped_column(Enum("pdf", "docx", name="file_type"))
    file_size: Mapped[int]
    category: Mapped[str | None] = mapped_column(Category)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    chunks: Mapped[list["DocumentChunk"]] = relationship(back_populates="document", cascade="all, delete", passive_deletes=True)


class DocumentChunk(Base):
    """The primary key is also the vector ID in FAISS. That is how both stay linked."""

    __tablename__ = "document_chunks"
    __table_args__ = (UniqueConstraint("document_id", "chunk_index"), MYSQL)

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="CASCADE"))
    chunk_index: Mapped[int]
    page_number: Mapped[int | None]  # NULL for DOCX, which has no fixed pages
    content: Mapped[str] = mapped_column(LONGTEXT)

    document: Mapped[KnowledgeDocument] = relationship(back_populates="chunks")


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    __table_args__ = MYSQL

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (Index(None, "is_knowledge_gap", "created_at"), MYSQL)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(Enum("user", "assistant", name="chat_role"))
    content: Mapped[str] = mapped_column(LONGTEXT)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    top_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    mode: Mapped[str | None] = mapped_column(String(20))
    is_knowledge_gap: Mapped[bool] = mapped_column(Boolean, default=False)  # set on the question
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (UniqueConstraint("user_id", "message_id"), MYSQL)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    message_id: Mapped[int] = mapped_column(ForeignKey("chat_messages.id", ondelete="CASCADE"))
    is_helpful: Mapped[bool] = mapped_column(Boolean)
    comment: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index(None, "user_id", "is_read"), MYSQL)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    ticket_id: Mapped[int | None] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(150))
    message: Mapped[str] = mapped_column(String(500))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index(None, "created_at"), Index(None, "action"), MYSQL)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str | None] = mapped_column(String(40))
    entity_id: Mapped[int | None]
    details: Mapped[str | None] = mapped_column(String(500))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
