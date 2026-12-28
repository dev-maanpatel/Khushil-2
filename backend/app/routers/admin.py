"""Users, departments, notifications and audit logs."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.models import ACTIVE_STATUSES, AuditLog, Department, Notification, Ticket, User
from app.schemas import DepartmentIn, DepartmentOut, NotificationOut, Role, UserCreateIn, UserOut, UserUpdateIn
from app.security import AdminUser, CurrentUser, DbSession, hash_password
from app.services.records import audit

router = APIRouter(prefix="/api", tags=["Administration"])


# ---------- Users ----------
@router.get("/users", response_model=list[UserOut])
def list_users(
    user: AdminUser, db: DbSession, role: Role | None = None, search: Annotated[str, Query(max_length=100)] = ""
):
    query = select(User).options(joinedload(User.department)).order_by(User.full_name)
    if role:
        query = query.where(User.role == role)
    if search.strip():
        term = search.strip()
        query = query.where(or_(User.full_name.contains(term, autoescape=True), User.email.contains(term, autoescape=True)))
    return db.scalars(query).all()


def check_department(db, department_id: int | None) -> None:
    if department_id and db.get(Department, department_id) is None:
        raise HTTPException(422, "Choose a valid department.")


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(data: UserCreateIn, request: Request, admin: AdminUser, db: DbSession):
    check_department(db, data.department_id)
    user = User(
        full_name=data.full_name, email=data.email.lower(), password_hash=hash_password(data.password),
        role=data.role, department_id=data.department_id, skills=data.skills,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists.") from None
    audit(db, request, admin, "user.created", "user", user.id, f"{user.email} ({user.role})")
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdateIn, request: Request, admin: AdminUser, db: DbSession):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found.")
    changes = data.model_dump(exclude_unset=True)
    if any(changes.get(k, 0) is None for k in ("full_name", "role", "skills", "is_active")):
        raise HTTPException(422, "Only the department can be empty.")
    stops_admin = changes.get("role", user.role) != user.role or changes.get("is_active") is False
    if user.id == admin.id and stops_admin:
        raise HTTPException(409, "You cannot remove your own admin access.")
    check_department(db, changes.get("department_id"))
    if user.role == "engineer" and stops_admin:
        active = db.scalar(
            select(func.count(Ticket.id)).where(Ticket.engineer_id == user.id, Ticket.status.in_(ACTIVE_STATUSES))
        )
        if active:
            raise HTTPException(409, f"Reassign this engineer's {active} active tickets first.")
    for field, value in changes.items():
        setattr(user, field, value)
    audit(db, request, admin, "user.updated", "user", user.id, f"{user.email}: {', '.join(changes)}")
    db.commit()
    db.refresh(user)
    return user


# ---------- Departments ----------
@router.get("/departments")
def list_departments(user: AdminUser, db: DbSession):
    people = select(func.count(User.id)).where(User.department_id == Department.id).scalar_subquery()
    tickets = select(func.count(Ticket.id)).where(Ticket.department_id == Department.id).scalar_subquery()
    rows = db.execute(select(Department, people, tickets).order_by(Department.name)).all()
    return [{**DepartmentOut.model_validate(d).model_dump(), "users": u, "tickets": t} for d, u, t in rows]


def _save_department(db, request, admin, department: Department, action: str) -> Department:
    db.add(department)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A department with this name already exists.") from None
    audit(db, request, admin, action, "department", department.id, department.name)
    db.commit()
    return department


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(data: DepartmentIn, request: Request, admin: AdminUser, db: DbSession):
    return _save_department(db, request, admin, Department(**data.model_dump()), "department.created")


@router.put("/departments/{department_id}", response_model=DepartmentOut)
def update_department(department_id: int, data: DepartmentIn, request: Request, admin: AdminUser, db: DbSession):
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(404, "Department not found.")
    department.name, department.description = data.name, data.description
    return _save_department(db, request, admin, department, "department.updated")


@router.delete("/departments/{department_id}", status_code=204)
def delete_department(department_id: int, request: Request, admin: AdminUser, db: DbSession):
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(404, "Department not found.")
    audit(db, request, admin, "department.deleted", "department", department.id, department.name)
    db.delete(department)
    try:
        db.commit()
    except IntegrityError:  # the foreign key protects departments that are in use
        db.rollback()
        raise HTTPException(409, "This department still has users or tickets.") from None


# ---------- Notifications ----------
@router.get("/notifications")
def list_notifications(user: CurrentUser, db: DbSession):
    mine = Notification.user_id == user.id
    items = db.scalars(select(Notification).where(mine).order_by(Notification.id.desc()).limit(50)).all()
    unread = db.scalar(select(func.count(Notification.id)).where(mine, Notification.is_read.is_(False)))
    return {"unread": unread, "items": [NotificationOut.model_validate(n) for n in items]}


@router.post("/notifications/read", status_code=204)
def mark_read(user: CurrentUser, db: DbSession, notification_id: int | None = None):
    """Mark one notification as read, or all of them when no ID is given."""
    query = update(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False))
    if notification_id is not None:
        query = query.where(Notification.id == notification_id)
    db.execute(query.values(is_read=True))
    db.commit()


# ---------- Audit logs ----------
@router.get("/audit-logs")
def list_audit_logs(
    user: AdminUser,
    db: DbSession,
    search: Annotated[str, Query(max_length=100)] = "",
    page: Annotated[int, Query(ge=1)] = 1,
):
    query = select(AuditLog, User.full_name).outerjoin(User, User.id == AuditLog.user_id)
    if term := search.strip():
        query = query.where(
            or_(*(c.contains(term, autoescape=True) for c in (AuditLog.action, AuditLog.details, User.full_name)))
        )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(AuditLog.id.desc()).offset((page - 1) * 25).limit(25)).all()
    items = [
        {
            "id": log.id, "user": name, "action": log.action, "entity_type": log.entity_type,
            "entity_id": log.entity_id, "details": log.details, "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat() + "Z",
        }
        for log, name in rows
    ]
    return {"items": items, "total": total}
