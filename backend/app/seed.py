"""Add demo data. Safe to run again: it stops if users already exist.

    .venv\\Scripts\\python -m app.seed
"""

import io
import json
import random
from datetime import timedelta

from docx import Document
from sqlalchemy import func, select

from app.ai import classifier, priority
from app.config import BACKEND_DIR
from app.database import SessionLocal, utcnow
from app.models import AiPrediction, Department, SlaPolicy, Ticket, TicketComment, TicketEvent, User
from app.routers.knowledge import store_document
from app.security import hash_password
from app.services import assignment
from app.services.sla import due_date, escalate_breaches

DEMO_PASSWORD = "Demo@12345"  # for local demonstrations only

DEPARTMENTS = {
    "Information Technology": "Helpdesk, infrastructure and security",
    "Human Resources": "Hiring, payroll and employee support",
    "Finance": "Accounts, billing and budgets",
    "Sales": "Customer sales and partnerships",
    "Operations": "Daily business operations",
    "Legal": "Contracts and compliance",
}
USERS = [
    ("Aarav Mehta", "admin", "admin", "Information Technology", []),
    ("Priya Sharma", "engineer", "engineer", "Information Technology", ["Network", "Security"]),
    ("Rohan Patel", "rohan", "engineer", "Information Technology", ["Hardware", "Printer"]),
    ("Neha Desai", "neha", "engineer", "Information Technology", ["Software", "Email", "Account Access"]),
    ("Kavya Joshi", "employee", "employee", "Finance", []),
    ("Arjun Nair", "arjun", "employee", "Sales", []),
    ("Meera Iyer", "meera", "employee", "Human Resources", []),
    ("Vikram Singh", "vikram", "employee", "Operations", []),
    ("Ananya Rao", "ananya", "employee", "Sales", []),
    ("Dev Trivedi", "dev", "employee", "Legal", []),
]
# (title, description, true category)
ISSUES = [
    ("VPN times out when working from home", "The VPN client connects for a few seconds and then times out. My internet works normally.", "Network"),
    ("Laptop does not turn on", "I pressed the power button many times but the laptop shows no light. I am unable to work.", "Hardware"),
    ("Outlook is not receiving new emails", "Outlook shows Disconnected at the bottom since this morning. Webmail works in the browser.", "Email"),
    ("Clicked a link in a suspicious email", "The message looked like it came from HR and asked for my password. I opened the link by mistake.", "Security"),
    ("Printer on second floor is offline", "Print jobs stay in the queue and the printer shows offline for our team.", "Printer"),
    ("Account locked after password attempts", "I entered the wrong password several times and now my account is locked.", "Account Access"),
    ("Excel crashes with large budget file", "Excel closes when I open the yearly budget spreadsheet. Smaller files work.", "Software"),
    ("Office Wi-Fi keeps disconnecting", "The wireless network drops every few minutes in the meeting room.", "Network"),
    ("Request to install Power BI Desktop", "I would like Power BI Desktop installed for the monthly sales report.", "Software"),
    ("External monitor shows no signal", "My second monitor stays black after I connected it to the docking station.", "Hardware"),
    ("Need access to the finance shared folder", "I get a permission denied message when I open the shared folder for invoices.", "Account Access"),
    ("Paper jam near reception", "Paper is stuck inside the printer and I cannot pull it out.", "Printer"),
    ("Mailbox is full", "I cannot receive messages because my mailbox storage is full.", "Email"),
    ("Files are encrypted with a ransom note", "My documents have a strange extension and a ransom note is shown on the screen.", "Security"),
    ("Laptop battery drains in one hour", "The battery goes from full to empty in about one hour, even with few programs open.", "Hardware"),
    ("Entire sales team lost internet", "The whole team has no network connection. Websites and internal tools are down.", "Network"),
    ("CRM shows an internal server error", "The CRM application shows an error page after the last update when I open a customer.", "Software"),
    ("New phone, authenticator app is missing", "I changed my phone and the two factor code is not available, so I cannot sign in.", "Account Access"),
    ("Calendar invites are missing in Outlook", "Meeting invites reach my colleagues but do not show in my Outlook calendar.", "Email"),
    ("Printed pages have black lines", "Every page from the colour printer has two black lines on the left side.", "Printer"),
]


def make_docx(pages: list[list[str]]) -> bytes:
    document = Document()
    for heading, *lines in pages:
        document.add_heading(heading, level=1)
        for line in lines:
            document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def add_tickets(db, users: dict[str, User]) -> None:
    rng = random.Random(7)  # same demo data every time
    now = utcnow()
    # Dev has no tickets, so the "never created a ticket" report has a result.
    employees = [users[name] for name in ("employee", "arjun", "meera", "vikram", "ananya")]
    engineers = [u for u in users.values() if u.role == "engineer"]
    version = classifier.get_metrics()["version"]
    unassigned = []
    for number in range(70):
        late_critical = number == 64  # one outage is past its deadline, so the SLA pages have an example
        title, description, true_category = ISSUES[15 if late_critical else number % len(ISSUES)]
        # Six months of history, with the newest 14 tickets from the last day.
        age = timedelta(hours=rng.randint(1, 20)) if number >= 56 else timedelta(days=rng.randint(3, 170), hours=rng.randint(0, 9))
        created = now - (timedelta(hours=6) if late_critical else age)
        employee = rng.choice(employees)
        text = f"{title} {description}"
        predicted, confidence = classifier.predict(text)
        level, reason = priority.predict(text, true_category)
        ticket = Ticket(
            title=title, description=description, category=true_category, priority=level, employee_id=employee.id,
            department_id=employee.department_id, created_at=created, updated_at=created,
            due_at=due_date(db, level, created),
        )
        db.add(ticket)
        db.flush()
        db.add(TicketEvent(ticket_id=ticket.id, user_id=employee.id, event_type="created", new_value=ticket.number, created_at=created))

        finished = number < 56
        db.add(
            AiPrediction(
                ticket_id=ticket.id, predicted_category=predicted, confidence=round(confidence, 4),
                predicted_priority=level, priority_reason=reason, model_version=version, created_at=created,  # confirmed_category stays empty: no person checked these
            )
        )
        if not finished and number % 3 == 0:
            ticket.status = "open"
            unassigned.append(ticket)
            continue

        engineer = next(e for e in engineers if true_category in e.skills)
        ticket.engineer_id = engineer.id
        started = created + timedelta(minutes=rng.randint(5, 50))
        ticket.first_response_at = started
        db.add(TicketEvent(ticket_id=ticket.id, user_id=users["admin"].id, event_type="assigned", new_value=engineer.full_name, created_at=started))
        db.add(TicketComment(ticket_id=ticket.id, user_id=engineer.id, body="Thanks for reporting this. I am checking it now.", created_at=started))
        if finished:
            allowed = (ticket.due_at - created).total_seconds() / 60
            factor = rng.uniform(1.1, 1.7) if rng.random() < 0.15 else rng.uniform(0.15, 0.85)
            ticket.resolved_at = max(started, (created + timedelta(minutes=allowed * factor)).replace(microsecond=0))
            ticket.resolved_at = min(ticket.resolved_at, now - timedelta(minutes=5))
            ticket.sla_breached = ticket.resolved_at > ticket.due_at
            ticket.status = "closed" if number % 4 else "resolved"
            ticket.resolution = "Followed the knowledge base steps and confirmed with the employee that the issue is fixed."
            ticket.updated_at = ticket.resolved_at
            db.add(TicketEvent(ticket_id=ticket.id, user_id=engineer.id, event_type="status_changed", old_value="in_progress", new_value="resolved", created_at=ticket.resolved_at))
        else:
            ticket.status = "pending" if number % 3 == 1 else "in_progress"
    db.flush()
    for ticket in unassigned:  # after all tickets exist, so the workload is correct
        assignment.recommend(db, ticket)


def seed() -> None:
    with SessionLocal() as db:
        if db.scalar(select(func.count(User.id))):
            print("Users already exist, so no demo data was added.")
            return
        departments = {name: Department(name=name, description=text) for name, text in DEPARTMENTS.items()}
        db.add_all(departments.values())
        for level, respond, resolve in (("critical", 15, 240), ("high", 60, 480), ("medium", 240, 1440), ("low", 480, 4320)):
            db.add(SlaPolicy(priority=level, response_minutes=respond, resolution_minutes=resolve))
        db.flush()
        joined = utcnow() - timedelta(days=180)
        users = {}
        for full_name, name, role, department, skills in USERS:
            users[name] = User(
                full_name=full_name, email=f"{name}@resolveiq.example.com", role=role, skills=skills, created_at=joined,
                department_id=departments[department].id, password_hash=hash_password(DEMO_PASSWORD),
            )
        db.add_all(users.values())
        db.flush()
        add_tickets(db, users)
        db.commit()
        escalate_breaches(db)
        print("Added users, departments, SLA policies and 70 demo tickets.")

        for article in json.loads((BACKEND_DIR / "data" / "knowledge_articles.json").read_text(encoding="utf-8")):
            name = article["title"].replace(" ", "_") + ".docx"
            store_document(db, users["admin"], article["title"], name, make_docx(article["pages"]), article["category"])
        print("Added 8 knowledge documents to MySQL and FAISS.")


if __name__ == "__main__":
    seed()
