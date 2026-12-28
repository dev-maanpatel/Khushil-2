"""Pydantic models: validate requests and shape responses."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, PlainSerializer, StringConstraints

# MySQL returns UTC without a zone. Add it so browsers show the correct local time.
UtcDatetime = Annotated[
    datetime,
    PlainSerializer(lambda v: v.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z"), when_used="json"),
]
Role = Literal["employee", "engineer", "admin"]
Category = Literal["Hardware", "Software", "Network", "Account Access", "Email", "Security", "Printer"]
Priority = Literal["low", "medium", "high", "critical"]
Status = Literal["open", "in_progress", "pending", "resolved", "closed"]


def Text(low: int, high: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=low, max_length=high)]


Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Users ----------
class RegisterIn(BaseModel):
    full_name: Text(2, 120)
    email: EmailStr
    password: Password
    department_id: int | None = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class PasswordIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: Password


class DepartmentIn(BaseModel):
    name: Text(2, 100)
    description: Annotated[str, StringConstraints(max_length=255)] | None = None


class DepartmentOut(Out):
    id: int
    name: str
    description: str | None


class UserBrief(Out):
    id: int
    full_name: str
    role: Role


class UserOut(UserBrief):
    email: str
    department: DepartmentOut | None
    skills: list[str]
    is_active: bool
    created_at: UtcDatetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserCreateIn(RegisterIn):
    role: Role = "employee"
    skills: list[Category] = []


class UserUpdateIn(BaseModel):
    full_name: Text(2, 120) | None = None
    role: Role | None = None
    department_id: int | None = None
    skills: list[Category] | None = None
    is_active: bool | None = None


# ---------- Tickets ----------
class TicketText(BaseModel):
    title: Text(5, 200)
    description: Text(10, 5000)


class TicketCreateIn(TicketText):
    category: Category | None = None  # None means "use the AI prediction"


class TicketUpdateIn(BaseModel):
    category: Category | None = None
    priority: Priority | None = None
    engineer_id: int | None = None


class StatusIn(BaseModel):
    status: Status
    resolution: Text(5, 5000) | None = None


class CommentIn(BaseModel):
    body: Text(1, 5000)
    is_internal: bool = False


class TicketOut(Out):
    id: int
    number: str
    title: str
    description: str
    category: Category
    priority: Priority
    status: Status
    employee: UserBrief
    engineer: UserBrief | None
    department: DepartmentOut | None
    resolution: str | None
    due_at: UtcDatetime
    first_response_at: UtcDatetime | None
    resolved_at: UtcDatetime | None
    sla_breached: bool
    created_at: UtcDatetime
    updated_at: UtcDatetime


class TicketPage(BaseModel):
    items: list[TicketOut]
    total: int


class CommentOut(Out):
    id: int
    body: str
    is_internal: bool
    user: UserBrief
    created_at: UtcDatetime


class EventOut(Out):
    id: int
    event_type: str
    old_value: str | None
    new_value: str | None
    user: UserBrief | None
    created_at: UtcDatetime


class PredictionOut(Out):
    predicted_category: str
    confidence: float
    predicted_priority: str
    priority_reason: str
    confirmed_category: str | None
    model_version: str


class RecommendationOut(Out):
    id: int
    ticket_id: int
    kind: str
    content: str
    details: list
    engineer: UserBrief | None
    mode: str
    status: str
    created_at: UtcDatetime


class TicketDetail(TicketOut):
    comments: list[CommentOut]
    events: list[EventOut]
    prediction: PredictionOut | None
    recommendations: list[RecommendationOut]


class ReviewIn(BaseModel):
    approve: bool
    content: Text(5, 5000) | None = None  # an edited solution


# ---------- Knowledge and chat ----------
class DocumentOut(Out):
    id: int
    title: str
    file_name: str
    file_type: str
    file_size: int
    category: str | None
    created_at: UtcDatetime
    chunk_count: int = 0


class QuestionIn(BaseModel):
    question: Text(3, 1000)
    session_id: int | None = None


class ChatSessionOut(Out):
    id: int
    title: str
    updated_at: UtcDatetime


class ChatMessageOut(Out):
    id: int
    role: str
    content: str
    sources: list
    mode: str | None
    created_at: UtcDatetime
    is_helpful: bool | None = None


class AnswerOut(BaseModel):
    session_id: int
    question: ChatMessageOut
    answer: ChatMessageOut


class FeedbackIn(BaseModel):
    is_helpful: bool
    comment: Annotated[str, StringConstraints(max_length=500)] | None = None


# ---------- Other ----------
class NotificationOut(Out):
    id: int
    ticket_id: int | None
    title: str
    message: str
    is_read: bool
    created_at: UtcDatetime


class SlaPolicyOut(Out):
    id: int
    priority: Priority
    response_minutes: int
    resolution_minutes: int


class SlaPolicyIn(BaseModel):
    response_minutes: int = Field(ge=5, le=43200)
    resolution_minutes: int = Field(ge=15, le=43200)
