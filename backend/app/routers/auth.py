"""Registration, login and profile."""

import time
from collections import defaultdict
from threading import Lock

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Department, User
from app.schemas import DepartmentOut, LoginIn, PasswordIn, RegisterIn, TokenOut, UserOut
from app.security import DUMMY_HASH, CurrentUser, DbSession, create_token, hash_password, verify_password
from app.services.records import audit

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# Slow down password guessing: 5 failures per email and address in 15 minutes.
MAX_FAILURES, WINDOW_SECONDS = 5, 900
_failures: dict[tuple[str, str], list[float]] = defaultdict(list)
_lock = Lock()


def _recent_failures(key: tuple[str, str]) -> int:
    with _lock:
        recent = [t for t in _failures.get(key, []) if time.monotonic() - t < WINDOW_SECONDS]
        if recent:
            _failures[key] = recent
        else:
            _failures.pop(key, None)
        return len(recent)


@router.get("/departments", response_model=list[DepartmentOut])
def registration_departments(db: DbSession):
    """Public list for the registration form."""
    return db.scalars(select(Department).order_by(Department.name)).all()


@router.post("/register", response_model=TokenOut, status_code=201)
def register(data: RegisterIn, request: Request, db: DbSession):
    """Anyone who registers is an employee. Only an admin can grant other roles."""
    if data.department_id and db.get(Department, data.department_id) is None:
        raise HTTPException(422, "Choose a valid department.")
    user = User(
        full_name=data.full_name, email=data.email.lower(), password_hash=hash_password(data.password),
        department_id=data.department_id, role="employee",
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists.") from None
    audit(db, request, user, "user.registered", "user", user.id)
    db.commit()
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, db: DbSession):
    email = data.email.lower()
    key = (email, request.client.host if request.client else "")
    if _recent_failures(key) >= MAX_FAILURES:
        raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")
    user = db.scalar(select(User).where(User.email == email))
    valid = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    if not (user and valid and user.is_active):
        with _lock:
            _failures[key].append(time.monotonic())
        audit(db, request, user, "login.failed", details=email)
        db.commit()
        raise HTTPException(401, "Incorrect email or password.")
    with _lock:
        _failures.pop(key, None)
    audit(db, request, user, "login.success", "user", user.id)
    db.commit()
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.put("/password", status_code=204)
def change_password(data: PasswordIn, request: Request, user: CurrentUser, db: DbSession):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Your current password is incorrect.")
    user.password_hash = hash_password(data.new_password)
    audit(db, request, user, "password.changed", "user", user.id)
    db.commit()
