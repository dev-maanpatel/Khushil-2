"""Smart engineer assignment: a transparent score out of 100.

50 points  the engineer lists the ticket category as a skill
30 points  low workload (minus 6 for each active ticket)
20 points  experience (4 for each resolved ticket in this category)
"""

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import ACTIVE_STATUSES, AiRecommendation, Ticket, User


def rank_engineers(db: Session, category: str) -> list[dict]:
    active = func.coalesce(func.sum(case((Ticket.status.in_(ACTIVE_STATUSES), 1), else_=0)), 0)
    solved = func.coalesce(
        func.sum(case((Ticket.status.in_(("resolved", "closed")) & (Ticket.category == category), 1), else_=0)), 0
    )
    # LEFT JOIN keeps engineers who have no tickets yet.
    rows = db.execute(
        select(User, active, solved)
        .outerjoin(Ticket, Ticket.engineer_id == User.id)
        .where(User.role == "engineer", User.is_active)
        .group_by(User.id)
    ).all()
    ranking = []
    for user, active_count, solved_count in rows:
        has_skill = category in (user.skills or [])
        score = (50 if has_skill else 0) + max(0, 30 - 6 * int(active_count)) + min(20, 4 * int(solved_count))
        ranking.append(
            {
                "engineer_id": user.id,
                "name": user.full_name,
                "score": score,
                "has_skill": has_skill,
                "active_tickets": int(active_count),
                "resolved_in_category": int(solved_count),
            }
        )
    return sorted(ranking, key=lambda r: (-r["score"], r["active_tickets"], r["name"]))


def recommend(db: Session, ticket: Ticket) -> AiRecommendation | None:
    """Store the best engineer as a pending suggestion. An admin must approve it."""
    ranking = rank_engineers(db, ticket.category)
    if not ranking:
        return None
    best = ranking[0]
    skill = f"handles {ticket.category}" if best["has_skill"] else f"no {ticket.category} specialist is available"
    recommendation = AiRecommendation(
        ticket_id=ticket.id,
        kind="assignment",
        engineer_id=best["engineer_id"],
        content=(
            f"{best['name']}: {skill}, {best['active_tickets']} active tickets, "
            f"{best['resolved_in_category']} resolved in this category."
        ),
        details=ranking[:3],
        mode="rules",
    )
    db.add(recommendation)
    return recommendation
