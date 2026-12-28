"""Helpers that add timeline, notification and audit rows.

They only call db.add(). The caller commits, so the change and its history are
saved in the same MySQL transaction: either everything is stored or nothing is.
"""

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Notification, Ticket, TicketEvent, User


def add_event(db: Session, ticket: Ticket, user: User | None, kind: str, old=None, new=None) -> None:
    db.add(
        TicketEvent(
            ticket_id=ticket.id,
            user_id=user.id if user else None,
            event_type=kind,
            old_value=str(old)[:255] if old is not None else None,
            new_value=str(new)[:255] if new is not None else None,
        )
    )


def notify(db: Session, user_ids, title: str, message: str, ticket: Ticket | None = None) -> None:
    for user_id in {i for i in user_ids if i}:
        db.add(
            Notification(
                user_id=user_id, ticket_id=ticket.id if ticket else None, title=title[:150], message=message[:500]
            )
        )


def admin_ids(db: Session) -> list[int]:
    return list(db.scalars(select(User.id).where(User.role == "admin", User.is_active)))


def audit(
    db: Session,
    request: Request | None,
    user: User | None,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    details: str | None = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user.id if user else None,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details[:500] if details else None,
            ip_address=request.client.host if request and request.client else None,
        )
    )
