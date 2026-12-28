"""SLA due dates, breach detection and escalation."""

import logging
import threading
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal, utcnow
from app.models import ACTIVE_STATUSES, SlaPolicy, Ticket
from app.services.records import add_event, admin_ids, notify

log = logging.getLogger("resolveiq")
# Used only if a policy row is missing.
DEFAULT_MINUTES = {"critical": 240, "high": 480, "medium": 1440, "low": 4320}


def due_date(db: Session, priority: str, start: datetime) -> datetime:
    minutes = db.scalar(select(SlaPolicy.resolution_minutes).where(SlaPolicy.priority == priority))
    return start + timedelta(minutes=minutes or DEFAULT_MINUTES[priority])


def escalate_breaches(db: Session) -> int:
    """Mark overdue tickets once and alert the engineer and all admins."""
    now = utcnow()
    overdue = db.scalars(
        select(Ticket)
        .where(Ticket.status.in_(ACTIVE_STATUSES), Ticket.due_at < now, Ticket.sla_breached.is_(False))
        .with_for_update(skip_locked=True)
    ).all()
    admins = admin_ids(db) if overdue else []
    for ticket in overdue:
        ticket.sla_breached = True
        ticket.escalated_at = now
        add_event(db, ticket, None, "sla_breached", new=ticket.priority)
        notify(
            db, [*admins, ticket.engineer_id], f"SLA breached: {ticket.number}",
            f'"{ticket.title}" passed its {ticket.priority} priority deadline.', ticket,
        )
    db.commit()
    return len(overdue)


def start_monitor() -> threading.Event:
    """Check for breaches in the background. Set the returned event to stop."""
    stop = threading.Event()

    def run() -> None:
        while not stop.wait(get_settings().sla_check_seconds):
            try:
                with SessionLocal() as db:
                    escalate_breaches(db)
            except Exception:  # keep monitoring even if MySQL restarts
                log.exception("SLA check failed")

    threading.Thread(target=run, daemon=True, name="sla-monitor").start()
    return stop
