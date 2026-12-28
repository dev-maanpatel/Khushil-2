"""Tickets, comments and AI recommendations."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import case, func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.ai import classifier, priority, rag, similarity
from app.database import utcnow
from app.models import (
    ACTIVE_STATUSES, AiPrediction, AiRecommendation, Ticket, TicketComment, TicketEvent, User,
)
from app.schemas import (
    Category, CommentIn, CommentOut, Priority, RecommendationOut, ReviewIn, Status, StatusIn, TicketCreateIn,
    TicketDetail, TicketOut, TicketPage, TicketText, TicketUpdateIn,
)
from app.security import AdminUser, CurrentUser, DbSession, StaffUser
from app.services import assignment
from app.services.records import add_event, admin_ids, audit, notify
from app.services.sla import due_date

router = APIRouter(prefix="/api", tags=["Tickets"])

TRANSITIONS = {
    "open": {"in_progress", "pending", "resolved"},
    "in_progress": {"pending", "resolved"},
    "pending": {"in_progress", "resolved"},
    "resolved": {"closed", "open"},
    "closed": set(),
}


# ---------- Access rules ----------
def visible_to(user: User):
    """WHERE condition: which tickets may this user see?"""
    if user.role == "admin":
        return True
    if user.role == "engineer":  # own work plus the unassigned queue
        return or_(Ticket.engineer_id == user.id, Ticket.engineer_id.is_(None), Ticket.employee_id == user.id)
    return Ticket.employee_id == user.id


def load_ticket(db: Session, ticket_id: int, user: User, lock: bool = False) -> Ticket:
    query = select(Ticket).where(Ticket.id == ticket_id, visible_to(user))
    if lock:  # SELECT ... FOR UPDATE: two people cannot change one ticket together
        query = query.with_for_update()
    ticket = db.scalar(query)
    if ticket is None:  # 404 also hides that another user's ticket exists
        raise HTTPException(404, "Ticket not found.")
    return ticket


def handles(user: User, ticket: Ticket) -> bool:
    return user.role == "admin" or (user.role == "engineer" and ticket.engineer_id == user.id)


def require_handler(user: User, ticket: Ticket) -> None:
    if not handles(user, ticket):
        raise HTTPException(403, "Only the assigned engineer or an admin can do this.")


def require_active(ticket: Ticket) -> None:
    if ticket.status not in ACTIVE_STATUSES:
        raise HTTPException(409, "This ticket is already resolved or closed.")


# ---------- AI helpers ----------
def similar_tickets(db: Session, text: str, user: User, exclude_id: int = 0) -> list[dict]:
    """Compare with recent active tickets that this user is allowed to see."""
    recent = db.scalars(
        select(Ticket)
        .where(Ticket.status.in_(ACTIVE_STATUSES), Ticket.id != exclude_id, visible_to(user))
        .order_by(Ticket.id.desc())
        .limit(500)
    ).all()
    by_id = {t.id: t for t in recent}
    matches = similarity.find_similar(text, [(t.id, f"{t.title} {t.description}") for t in recent])
    return [
        {"id": i, "number": by_id[i].number, "title": by_id[i].title, "status": by_id[i].status, "score": round(s, 4)}
        for i, s in matches
    ]


def analyze_text(text: str) -> dict:
    category, confidence = classifier.predict(text)
    level, reason = priority.predict(text, category)
    return {"category": category, "confidence": round(confidence, 4), "priority": level, "priority_reason": reason}


@router.post("/tickets/analyze")
def analyze(data: TicketText, user: CurrentUser, db: DbSession):
    """Preview the AI result before the employee submits."""
    text = f"{data.title} {data.description}"
    return {**analyze_text(text), "duplicates": similar_tickets(db, text, user)}


# ---------- Create, read, update, delete ----------
@router.post("/tickets", response_model=TicketOut, status_code=201)
def create_ticket(data: TicketCreateIn, request: Request, user: CurrentUser, db: DbSession):
    text = f"{data.title} {data.description}"
    result = analyze_text(text)
    category = data.category or result["category"]
    level, reason = priority.predict(text, category)
    now = utcnow()
    ticket = Ticket(
        title=data.title, description=data.description, category=category, priority=level, status="open",
        employee_id=user.id, department_id=user.department_id, created_at=now, due_at=due_date(db, level, now),
    )
    db.add(ticket)
    db.flush()  # sends the INSERT, so ticket.id exists before we commit
    db.add(
        AiPrediction(
            ticket_id=ticket.id, predicted_category=result["category"], confidence=result["confidence"],
            predicted_priority=level, priority_reason=reason, model_version=classifier.get_metrics()["version"],
        )
    )
    add_event(db, ticket, user, "created", new=ticket.number)
    assignment.recommend(db, ticket)
    notify(db, admin_ids(db), f"New {level} ticket: {ticket.number}", ticket.title, ticket)
    audit(db, request, user, "ticket.created", "ticket", ticket.id, ticket.title)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/tickets", response_model=TicketPage)
def list_tickets(
    user: CurrentUser,
    db: DbSession,
    search: Annotated[str, Query(max_length=100)] = "",
    status: Status | None = None,
    priority: Priority | None = None,
    category: Category | None = None,
    scope: Annotated[str, Query(pattern="^(all|mine|unassigned|breached|active)$")] = "all",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 15,
):
    filters = [visible_to(user)]
    if term := search.strip():
        number = term.upper().removeprefix("RIQ-").lstrip("0")
        matches = [Ticket.title.contains(term, autoescape=True), Ticket.description.contains(term, autoescape=True)]
        if number.isdigit():
            matches.append(Ticket.id == int(number))
        filters.append(or_(*matches))
    if status:
        filters.append(Ticket.status == status)
    if priority:
        filters.append(Ticket.priority == priority)
    if category:
        filters.append(Ticket.category == category)
    if scope == "mine":
        filters.append(Ticket.engineer_id == user.id if user.role != "employee" else Ticket.employee_id == user.id)
    elif scope == "unassigned":
        filters += [Ticket.engineer_id.is_(None), Ticket.status.in_(ACTIVE_STATUSES)]
    elif scope == "breached":
        filters.append(Ticket.sla_breached)
    elif scope == "active":
        filters.append(Ticket.status.in_(ACTIVE_STATUSES))

    total = db.scalar(select(func.count(Ticket.id)).where(*filters))
    # Active work first, then newest.
    active_first = case((Ticket.status.in_(ACTIVE_STATUSES), 0), else_=1)
    items = db.scalars(
        select(Ticket)
        .options(joinedload(Ticket.employee), joinedload(Ticket.engineer), joinedload(Ticket.department))
        .where(*filters)
        .order_by(active_first, Ticket.created_at.desc(), Ticket.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {"items": items, "total": total}


@router.get("/tickets/{ticket_id}", response_model=TicketDetail)
def get_ticket(ticket_id: int, user: CurrentUser, db: DbSession):
    ticket = load_ticket(db, ticket_id, user)
    staff = user.role != "employee" and (handles(user, ticket) or ticket.engineer_id is None)
    comments = select(TicketComment).where(TicketComment.ticket_id == ticket.id).order_by(TicketComment.id)
    recommendations = []
    if staff:
        recommendations = db.scalars(
            select(AiRecommendation).where(AiRecommendation.ticket_id == ticket.id).order_by(AiRecommendation.id.desc())
        ).all()
    else:  # employees never see internal notes or unapproved AI output
        comments = comments.where(TicketComment.is_internal.is_(False))
    return {
        **TicketOut.model_validate(ticket).model_dump(),
        "comments": db.scalars(comments.options(joinedload(TicketComment.user))).all(),
        "events": db.scalars(
            select(TicketEvent).options(joinedload(TicketEvent.user))
            .where(TicketEvent.ticket_id == ticket.id).order_by(TicketEvent.id)
        ).all(),
        "prediction": db.scalar(select(AiPrediction).where(AiPrediction.ticket_id == ticket.id)) if staff else None,
        "recommendations": recommendations,
    }


@router.get("/tickets/{ticket_id}/similar")
def get_similar(ticket_id: int, user: StaffUser, db: DbSession):
    ticket = load_ticket(db, ticket_id, user)
    return similar_tickets(db, f"{ticket.title} {ticket.description}", user, exclude_id=ticket.id)


def set_engineer(db: Session, ticket: Ticket, engineer_id: int, actor: User) -> None:
    engineer = db.get(User, engineer_id)
    if engineer is None or engineer.role != "engineer" or not engineer.is_active:
        raise HTTPException(422, "Choose an active engineer.")
    if ticket.engineer_id == engineer.id:
        return
    old = db.get(User, ticket.engineer_id).full_name if ticket.engineer_id else None
    ticket.engineer_id = engineer.id
    add_event(db, ticket, actor, "assigned", old, engineer.full_name)
    # Any other open assignment suggestion is now out of date.
    db.execute(
        update(AiRecommendation)
        .where(AiRecommendation.ticket_id == ticket.id, AiRecommendation.kind == "assignment",
               AiRecommendation.status == "pending")
        .values(
            status=case((AiRecommendation.engineer_id == engineer.id, "approved"), else_="rejected"),
            reviewed_by=actor.id, reviewed_at=utcnow(),
        )
    )
    if engineer.id != actor.id:
        notify(db, [engineer.id], f"Assigned to you: {ticket.number}", ticket.title, ticket)
    notify(db, [ticket.employee_id], f"{ticket.number} has an engineer",
           f"{engineer.full_name} is handling your ticket.", ticket)


@router.patch("/tickets/{ticket_id}", response_model=TicketOut)
def update_ticket(ticket_id: int, data: TicketUpdateIn, request: Request, user: StaffUser, db: DbSession):
    ticket = load_ticket(db, ticket_id, user, lock=True)
    require_handler(user, ticket)
    require_active(ticket)
    changes = []
    if data.category:
        # A human confirmed the category, so it can be used to retrain the model.
        db.execute(update(AiPrediction).where(AiPrediction.ticket_id == ticket.id)
                   .values(confirmed_category=data.category))
        if data.category != ticket.category:
            add_event(db, ticket, user, "category_changed", ticket.category, data.category)
            changes.append(f"category={data.category}")
            ticket.category = data.category
    if data.priority and data.priority != ticket.priority:
        add_event(db, ticket, user, "priority_changed", ticket.priority, data.priority)
        changes.append(f"priority={data.priority}")
        ticket.priority = data.priority
        ticket.due_at = due_date(db, data.priority, ticket.created_at)
    if data.engineer_id:
        if user.role != "admin":
            raise HTTPException(403, "Only an admin can assign tickets.")
        set_engineer(db, ticket, data.engineer_id, user)
        changes.append(f"engineer={data.engineer_id}")
    if changes:
        audit(db, request, user, "ticket.updated", "ticket", ticket.id, ", ".join(changes))
    db.commit()
    db.refresh(ticket)
    return ticket


@router.post("/tickets/{ticket_id}/claim", response_model=TicketOut)
def claim_ticket(ticket_id: int, request: Request, user: StaffUser, db: DbSession):
    """An engineer takes a ticket from the unassigned queue."""
    ticket = load_ticket(db, ticket_id, user, lock=True)
    if user.role != "engineer":
        raise HTTPException(403, "Only engineers can claim tickets.")
    if ticket.engineer_id is not None:
        raise HTTPException(409, "This ticket is already assigned.")
    require_active(ticket)
    set_engineer(db, ticket, user.id, user)
    audit(db, request, user, "ticket.claimed", "ticket", ticket.id)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.post("/tickets/{ticket_id}/status", response_model=TicketOut)
def change_status(ticket_id: int, data: StatusIn, request: Request, user: CurrentUser, db: DbSession):
    ticket = load_ticket(db, ticket_id, user, lock=True)
    is_owner_action = ticket.employee_id == user.id and data.status in ("closed", "open")
    if not is_owner_action:
        require_handler(user, ticket)
    if data.status not in TRANSITIONS[ticket.status]:
        raise HTTPException(409, f"A ticket cannot go from {ticket.status} to {data.status}.")
    now = utcnow()
    old = ticket.status
    if data.status == "resolved":
        if not data.resolution:
            raise HTTPException(422, "Describe how the issue was resolved.")
        ticket.resolution = data.resolution
        ticket.resolved_at = now
        ticket.sla_breached = ticket.sla_breached or now > ticket.due_at
        # Resolving without changing the category confirms it.
        db.execute(
            update(AiPrediction)
            .where(AiPrediction.ticket_id == ticket.id, AiPrediction.confirmed_category.is_(None))
            .values(confirmed_category=ticket.category)
        )
    elif old == "resolved" and data.status == "open":  # reopened: the SLA clock restarts
        ticket.resolved_at = None
        ticket.sla_breached = False
        ticket.escalated_at = None
        ticket.due_at = due_date(db, ticket.priority, now)
    ticket.status = data.status
    if handles(user, ticket) and ticket.first_response_at is None:
        ticket.first_response_at = now
    add_event(db, ticket, user, "status_changed", old, data.status)
    people = {ticket.employee_id, ticket.engineer_id} - {user.id}
    notify(db, people, f"{ticket.number} is now {data.status.replace('_', ' ')}", ticket.title, ticket)
    audit(db, request, user, "ticket.status_changed", "ticket", ticket.id, f"{old} -> {data.status}")
    db.commit()
    db.refresh(ticket)
    return ticket


@router.post("/tickets/{ticket_id}/comments", response_model=CommentOut, status_code=201)
def add_comment(ticket_id: int, data: CommentIn, user: CurrentUser, db: DbSession):
    ticket = load_ticket(db, ticket_id, user, lock=True)
    if ticket.employee_id != user.id:
        require_handler(user, ticket)
    if data.is_internal and not handles(user, ticket):
        raise HTTPException(403, "Only support staff can add internal notes.")
    if ticket.status == "closed":
        raise HTTPException(409, "This ticket is closed.")
    comment = TicketComment(ticket_id=ticket.id, user_id=user.id, body=data.body, is_internal=data.is_internal)
    db.add(comment)
    if not data.is_internal:
        if handles(user, ticket) and ticket.employee_id != user.id and ticket.first_response_at is None:
            ticket.first_response_at = utcnow()
        people = {ticket.employee_id, ticket.engineer_id} - {user.id}
        notify(db, people, f"New reply on {ticket.number}", data.body[:200], ticket)
    db.commit()
    db.refresh(comment)
    return comment


@router.delete("/tickets/{ticket_id}", status_code=204)
def delete_ticket(ticket_id: int, request: Request, user: AdminUser, db: DbSession):
    """MySQL also deletes the comments, events and AI rows (ON DELETE CASCADE)."""
    ticket = load_ticket(db, ticket_id, user, lock=True)
    audit(db, request, user, "ticket.deleted", "ticket", ticket.id, ticket.title)
    db.delete(ticket)
    db.commit()


# ---------- AI recommendations with human approval ----------
@router.post("/tickets/{ticket_id}/recommend-solution", response_model=RecommendationOut, status_code=201)
def recommend_solution(ticket_id: int, user: StaffUser, db: DbSession):
    ticket = load_ticket(db, ticket_id, user)
    require_handler(user, ticket)
    require_active(ticket)
    result = rag.answer(db, f"{ticket.title}\n{ticket.description}")
    if result.mode == "no_match":
        raise HTTPException(404, "The knowledge base has no matching article for this ticket.")
    recommendation = AiRecommendation(
        ticket_id=ticket.id, kind="solution", content=result.text, details=result.sources, mode=result.mode
    )
    db.add(recommendation)
    db.commit()
    db.refresh(recommendation)
    return recommendation


@router.post("/tickets/{ticket_id}/recommend-engineer", response_model=RecommendationOut, status_code=201)
def recommend_engineer(ticket_id: int, user: AdminUser, db: DbSession):
    ticket = load_ticket(db, ticket_id, user, lock=True)
    require_active(ticket)
    recommendation = assignment.recommend(db, ticket)
    if recommendation is None:
        raise HTTPException(404, "There are no active engineers.")
    db.commit()
    db.refresh(recommendation)
    return recommendation


@router.get("/recommendations", response_model=list[RecommendationOut])
def pending_recommendations(user: AdminUser, db: DbSession):
    return db.scalars(
        select(AiRecommendation).join(Ticket)
        .where(AiRecommendation.status == "pending", Ticket.status.in_(ACTIVE_STATUSES))
        .order_by(AiRecommendation.id.desc()).limit(50)
    ).all()


@router.post("/recommendations/{recommendation_id}/review", response_model=RecommendationOut)
def review(recommendation_id: int, data: ReviewIn, request: Request, user: StaffUser, db: DbSession):
    """Nothing the AI suggests takes effect until a person approves it here."""
    recommendation = db.scalar(
        select(AiRecommendation).where(AiRecommendation.id == recommendation_id).with_for_update()
    )
    if recommendation is None:
        raise HTTPException(404, "Recommendation not found.")
    ticket = load_ticket(db, recommendation.ticket_id, user, lock=True)
    require_handler(user, ticket)
    if recommendation.kind == "assignment" and user.role != "admin":
        raise HTTPException(403, "Only an admin can approve assignments.")
    if recommendation.status != "pending":
        raise HTTPException(409, "This recommendation was already reviewed.")
    if data.approve:
        require_active(ticket)
        if recommendation.kind == "assignment":
            set_engineer(db, ticket, recommendation.engineer_id or 0, user)
        else:
            recommendation.content = data.content or recommendation.content
            db.add(TicketComment(ticket_id=ticket.id, user_id=user.id, body=recommendation.content))
            ticket.first_response_at = ticket.first_response_at or utcnow()
            notify(db, {ticket.employee_id} - {user.id}, f"Suggested solution for {ticket.number}",
                   "Your engineer approved a solution. Please try it.", ticket)
    recommendation.status = "approved" if data.approve else "rejected"
    recommendation.reviewed_by = user.id
    recommendation.reviewed_at = utcnow()
    add_event(db, ticket, user, f"ai_{recommendation.kind}_{recommendation.status}")
    audit(db, request, user, f"ai.{recommendation.kind}_{recommendation.status}", "ticket", ticket.id)
    db.commit()
    db.refresh(recommendation)
    return recommendation
