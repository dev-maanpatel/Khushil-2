"""Dashboards, SQL reports, AI analytics and SLA monitoring."""

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import case, func, select, text

from app.ai import classifier, vector_store
from app.config import get_settings
from app.database import utcnow
from app.models import (
    ACTIVE_STATUSES, PRIORITIES, AiPrediction, AiRecommendation, ChatMessage, Feedback, SlaPolicy, Ticket,
)
from app.routers.tickets import visible_to
from app.schemas import SlaPolicyIn, SlaPolicyOut, TicketOut
from app.security import AdminUser, CurrentUser, DbSession, StaffUser
from app.services.records import audit
from app.services.reports import load_reports, run_report

router = APIRouter(prefix="/api", tags=["Analytics"])


def count_if(condition):
    return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)


@router.get("/dashboard")
def dashboard(user: CurrentUser, db: DbSession):
    """Numbers for the signed-in user's own dashboard."""
    if user.role == "admin":
        scope = True
    elif user.role == "engineer":
        scope = Ticket.engineer_id == user.id
    else:
        scope = Ticket.employee_id == user.id
    now = utcnow()
    is_active = Ticket.status.in_(ACTIVE_STATUSES)
    totals = db.execute(
        select(
            func.count(Ticket.id).label("total"),
            count_if(Ticket.status == "open").label("open"),
            count_if(Ticket.status == "in_progress").label("in_progress"),
            count_if(Ticket.status == "pending").label("pending"),
            count_if(Ticket.status.in_(("resolved", "closed"))).label("resolved"),
            count_if(is_active & (Ticket.due_at < now)).label("overdue"),
            func.avg(func.timestampdiff(text("MINUTE"), Ticket.created_at, Ticket.resolved_at)).label("avg_minutes"),
        ).where(scope)
    ).one()._asdict()
    minutes = totals.pop("avg_minutes")

    def grouped(column):
        rows = db.execute(select(column, func.count(Ticket.id)).where(scope).group_by(column)).all()
        return {name: n for name, n in rows}

    start = (now - timedelta(days=29)).date()
    daily = dict(
        db.execute(
            select(func.date(Ticket.created_at), func.count(Ticket.id))
            .where(scope, Ticket.created_at >= start).group_by(func.date(Ticket.created_at))
        ).all()
    )
    days = [start + timedelta(days=i) for i in range(30)]
    by_priority = grouped(Ticket.priority)
    recent = db.scalars(select(Ticket).where(scope).order_by(is_active.desc(), Ticket.id.desc()).limit(6)).all()
    unassigned = 0
    if user.role != "employee":
        unassigned = db.scalar(select(func.count(Ticket.id)).where(Ticket.engineer_id.is_(None), is_active))
    return {
        "totals": {k: int(v) for k, v in totals.items()},
        "avg_resolution_hours": round(float(minutes) / 60, 1) if minutes is not None else None,
        "unassigned": unassigned,
        "daily": [{"date": d.isoformat(), "tickets": daily.get(d, 0)} for d in days],
        "by_category": sorted(
            ({"name": k, "tickets": v} for k, v in grouped(Ticket.category).items()), key=lambda r: -r["tickets"]
        ),
        "by_priority": [{"name": p, "tickets": by_priority.get(p, 0)} for p in PRIORITIES],
        "recent": [TicketOut.model_validate(t).model_dump(mode="json") for t in recent],
    }


# ---------- SQL reports ----------
@router.get("/reports")
def list_reports(user: AdminUser):
    return [{k: r[k] for k in ("key", "title", "concepts")} for r in load_reports().values()]


@router.get("/reports/{key}")
def get_report(key: str, user: AdminUser, db: DbSession):
    if key not in load_reports():
        raise HTTPException(404, "Report not found.")
    return run_report(db, key)


# ---------- AI analytics ----------
@router.get("/ai/analytics")
def ai_analytics(user: AdminUser, db: DbSession):
    confirmed, correct, avg_confidence, total = db.execute(
        select(
            func.count(AiPrediction.confirmed_category),
            count_if(AiPrediction.confirmed_category == AiPrediction.predicted_category),
            func.avg(AiPrediction.confidence),
            func.count(AiPrediction.id),
        )
    ).one()
    reviews = db.execute(
        select(AiRecommendation.kind, AiRecommendation.status, func.count())
        .group_by(AiRecommendation.kind, AiRecommendation.status)
    ).all()
    helpful, rated = db.execute(select(count_if(Feedback.is_helpful), func.count(Feedback.id))).one()
    questions, unanswered = db.execute(
        select(func.count(ChatMessage.id), count_if(ChatMessage.is_knowledge_gap)).where(ChatMessage.role == "user")
    ).one()
    # The same question asked many times is one bigger gap.
    question = func.lower(ChatMessage.content)
    gaps = db.execute(
        select(func.max(ChatMessage.content), func.count().label("times"), func.max(ChatMessage.created_at))
        .where(ChatMessage.is_knowledge_gap)
        .group_by(question)
        .order_by(func.count().desc(), func.max(ChatMessage.created_at).desc())
        .limit(20)
    ).all()
    return {
        "model": classifier.get_metrics(),
        "live": {
            "predictions": total,
            "confirmed": confirmed,
            "accuracy": round(int(correct) / confirmed, 4) if confirmed else None,
            "avg_confidence": float(avg_confidence) if avg_confidence is not None else None,
        },
        "reviews": [{"kind": k, "status": s, "count": n} for k, s, n in reviews],
        "assistant": {
            "questions": questions, "unanswered": int(unanswered), "rated": rated, "helpful": int(helpful),
            "mode": "openai" if get_settings().openai_api_key else "demo", **vector_store.status(),
        },
        "gaps": [{"question": q, "times": n, "last_asked": at.isoformat() + "Z"} for q, n, at in gaps],
    }


@router.post("/ai/retrain")
def retrain(request: Request, user: AdminUser, db: DbSession):
    """Train again, adding every ticket whose category a human confirmed."""
    rows = db.execute(
        select(Ticket.title, Ticket.description, AiPrediction.confirmed_category)
        .join(AiPrediction, AiPrediction.ticket_id == Ticket.id)
        .where(AiPrediction.confirmed_category.is_not(None))
    ).all()
    metrics = classifier.train([(f"{title} {body}", category) for title, body, category in rows])
    audit(db, request, user, "ai.model_retrained", details=f"{metrics['version']}, {len(rows)} confirmed tickets")
    db.commit()
    return metrics


# ---------- SLA ----------
@router.get("/sla/board", response_model=list[TicketOut])
def sla_board(user: StaffUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=200)] = 100):
    """Active tickets, the most urgent deadline first."""
    return db.scalars(
        select(Ticket).where(Ticket.status.in_(ACTIVE_STATUSES), visible_to(user)).order_by(Ticket.due_at).limit(limit)
    ).all()


@router.get("/sla/policies", response_model=list[SlaPolicyOut])
def sla_policies(user: CurrentUser, db: DbSession):
    return db.scalars(select(SlaPolicy).order_by(SlaPolicy.resolution_minutes)).all()


@router.put("/sla/policies/{policy_id}", response_model=SlaPolicyOut)
def update_policy(policy_id: int, data: SlaPolicyIn, request: Request, user: AdminUser, db: DbSession):
    """New targets apply to new tickets. Existing deadlines stay as promised."""
    policy = db.get(SlaPolicy, policy_id)
    if policy is None:
        raise HTTPException(404, "Policy not found.")
    if data.response_minutes > data.resolution_minutes:
        raise HTTPException(422, "The response target must be shorter than the resolution target.")
    policy.response_minutes, policy.resolution_minutes = data.response_minutes, data.resolution_minutes
    audit(db, request, user, "sla.updated", "sla_policy", policy.id,
          f"{policy.priority}: respond {data.response_minutes} min, resolve {data.resolution_minutes} min")
    db.commit()
    return policy
