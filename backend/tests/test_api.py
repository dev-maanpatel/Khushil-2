import io
from datetime import timedelta

import pytest
from docx import Document
from sqlalchemy import select

from app.services.reports import load_reports

VPN = {"title": "VPN connection times out", "description": "The vpn disconnects after a few seconds when I work from home."}


def new_ticket(client, headers, **changes):
    response = client.post("/api/tickets", json={**VPN, **changes}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def user_id(client, login, name):
    email = f"{name}@resolveiq.example.com"
    return next(u["id"] for u in client.get("/api/users", headers=login("admin")).json() if u["email"] == email)


# ---------- Authentication ----------
def test_registration_never_grants_a_role(client):
    data = {"full_name": "New Person", "email": "New@Example.com", "password": "LongEnough1", "role": "admin"}
    response = client.post("/api/auth/register", json=data)
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "employee"
    assert "password" not in response.text
    assert client.post("/api/auth/register", json=data).status_code == 409


def test_protected_routes_need_a_valid_token(client):
    assert client.get("/api/tickets").status_code == 401
    assert client.get("/api/tickets", headers={"Authorization": "Bearer fake.token.value"}).status_code == 401


def test_login_blocks_after_five_failures(client):
    data = {"email": "nobody@example.com", "password": "wrong-password"}
    assert [client.post("/api/auth/login", json=data).status_code for _ in range(6)] == [401] * 5 + [429]


@pytest.mark.parametrize("path", ["/api/users", "/api/departments", "/api/reports", "/api/audit-logs", "/api/ai/analytics"])
@pytest.mark.parametrize("name", ["employee", "engineer"])
def test_admin_pages_reject_other_roles(client, login, path, name):
    assert client.get(path, headers=login(name)).status_code == 403


def test_deactivated_user_loses_access_at_once(client, login):
    headers = login("dev")
    target = user_id(client, login, "dev")
    client.patch(f"/api/users/{target}", json={"is_active": False}, headers=login("admin"))
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    client.patch(f"/api/users/{target}", json={"is_active": True}, headers=login("admin"))
    assert client.get("/api/auth/me", headers=headers).status_code == 200


def test_admin_cannot_lock_themselves_out(client, login):
    target = user_id(client, login, "admin")
    assert client.patch(f"/api/users/{target}", json={"role": "employee"}, headers=login("admin")).status_code == 409


# ---------- Tickets ----------
def test_ai_classifies_a_new_ticket(client, login):
    ticket = new_ticket(client, login("employee"))
    assert ticket["category"] == "Network"
    detail = client.get(f"/api/tickets/{ticket['id']}", headers=login("admin")).json()
    assert detail["prediction"]["predicted_category"] == "Network"
    assert detail["recommendations"][0]["kind"] == "assignment"
    assert detail["recommendations"][0]["engineer"]["full_name"] == "Priya Sharma"
    assert detail["engineer"] is None  # only a suggestion until a human approves


def test_employee_cannot_see_other_tickets(client, login):
    ticket = new_ticket(client, login("arjun"))
    assert client.get(f"/api/tickets/{ticket['id']}", headers=login("meera")).status_code == 404
    names = {t["employee"]["full_name"] for t in client.get("/api/tickets?page_size=100", headers=login("meera")).json()["items"]}
    assert names == {"Meera Iyer"}


def test_full_ticket_life_cycle(client, login):
    employee, engineer, admin = login("employee"), login("engineer"), login("admin")
    ticket = new_ticket(client, employee)
    url = f"/api/tickets/{ticket['id']}"
    recommendation = client.get(url, headers=admin).json()["recommendations"][0]
    review = f"/api/recommendations/{recommendation['id']}/review"
    assert client.post(review, json={"approve": True}, headers=employee).status_code == 403
    assert client.post(review, json={"approve": True}, headers=admin).json()["status"] == "approved"
    assert client.post(review, json={"approve": True}, headers=admin).status_code == 409

    assert client.post(f"{url}/status", json={"status": "in_progress"}, headers=employee).status_code == 403
    assert client.post(f"{url}/status", json={"status": "in_progress"}, headers=engineer).status_code == 200
    note = {"body": "Secret internal note", "is_internal": True}
    assert client.post(f"{url}/comments", json=note, headers=engineer).status_code == 201
    assert client.post(f"{url}/comments", json=note, headers=employee).status_code == 403

    solution = client.post(f"{url}/recommend-solution", headers=engineer).json()
    assert solution["details"][0]["title"] == "VPN Connection Guide"
    seen = client.get(url, headers=employee).json()
    assert seen["recommendations"] == [] and seen["comments"] == []
    client.post(f"/api/recommendations/{solution['id']}/review", json={"approve": True}, headers=engineer)
    assert len(client.get(url, headers=employee).json()["comments"]) == 1

    assert client.post(f"{url}/status", json={"status": "resolved"}, headers=engineer).status_code == 422
    done = client.post(f"{url}/status", json={"status": "resolved", "resolution": "Reset the VPN profile."}, headers=engineer)
    assert done.json()["resolved_at"]
    assert client.get(url, headers=engineer).json()["prediction"]["confirmed_category"] == "Network"
    assert client.post(f"{url}/status", json={"status": "open"}, headers=employee).json()["resolved_at"] is None
    assert client.get("/api/notifications", headers=employee).json()["unread"] > 0


def test_ticket_can_be_claimed_only_once(client, login):
    ticket = new_ticket(client, login("employee"))
    url = f"/api/tickets/{ticket['id']}/claim"
    assert client.post(url, headers=login("engineer")).status_code == 200
    assert client.post(url, headers=login("rohan")).status_code == 404  # no longer in the queue


def test_duplicates_only_come_from_visible_tickets(client, login):
    text = {"title": "Projector lamp is broken", "description": "The projector lamp in the training hall is broken."}
    created = new_ticket(client, login("vikram"), **text)
    own = client.post("/api/tickets/analyze", json=text, headers=login("vikram")).json()
    assert own["duplicates"][0]["id"] == created["id"]
    other = client.post("/api/tickets/analyze", json=text, headers=login("meera")).json()
    assert created["id"] not in [d["id"] for d in other["duplicates"]]


def test_search_treats_sql_as_plain_text(client, login):
    response = client.get("/api/tickets", params={"search": "' OR 1=1 -- %"}, headers=login("admin"))
    assert response.status_code == 200 and response.json()["total"] == 0


def test_admin_delete_cascades(client, login):
    ticket = new_ticket(client, login("employee"))
    url = f"/api/tickets/{ticket['id']}"
    assert client.delete(url, headers=login("engineer")).status_code == 403
    assert client.delete(url, headers=login("admin")).status_code == 204
    assert client.get(url, headers=login("admin")).status_code == 404


def test_sla_breach_is_escalated_once(client, login):
    from app.database import SessionLocal, utcnow
    from app.models import Ticket, TicketEvent
    from app.services.sla import escalate_breaches

    ticket = new_ticket(client, login("employee"))
    with SessionLocal() as db:
        db.get(Ticket, ticket["id"]).due_at = utcnow() - timedelta(minutes=1)
        db.commit()
        assert escalate_breaches(db) == 1
        assert escalate_breaches(db) == 0
        events = db.scalars(select(TicketEvent.event_type).where(TicketEvent.ticket_id == ticket["id"])).all()
    assert events.count("sla_breached") == 1


# ---------- Knowledge base ----------
def docx_file(*lines: str) -> bytes:
    document, buffer = Document(), io.BytesIO()
    for line in lines:
        document.add_paragraph(line)
    document.save(buffer)
    return buffer.getvalue()


def test_upload_search_and_delete_stay_in_sync(client, login):
    admin, employee = login("admin"), login("employee")
    question = {"question": "How do I calibrate the zebrafish telescope?"}
    before = client.post("/api/chat", json=question, headers=employee).json()
    assert before["answer"]["mode"] == "no_match" and before["answer"]["sources"] == []

    data = docx_file("Zebrafish telescope guide", "To calibrate the zebrafish telescope, turn the blue dial twice.")
    files = {"file": ("guide.docx", data)}
    assert client.post("/api/documents", data={"title": "Telescope"}, files=files, headers=employee).status_code == 403
    document = client.post("/api/documents", data={"title": "Telescope"}, files=files, headers=admin).json()
    after = client.post("/api/chat", json=question, headers=employee).json()
    assert after["answer"]["sources"][0]["title"] == "Telescope" and "blue dial" in after["answer"]["content"]

    feedback = f"/api/chat/messages/{after['answer']['id']}/feedback"
    assert client.put(feedback, json={"is_helpful": True}, headers=employee).status_code == 204
    assert client.put(feedback, json={"is_helpful": True}, headers=login("meera")).status_code == 404
    assert client.get(f"/api/chat/sessions/{after['session_id']}", headers=login("meera")).status_code == 404

    assert client.delete(f"/api/documents/{document['id']}", headers=admin).status_code == 204
    assert client.post("/api/chat", json=question, headers=employee).json()["answer"]["mode"] == "no_match"
    gaps = client.get("/api/ai/analytics", headers=admin).json()["gaps"]
    assert any(g["question"] == question["question"] and g["times"] == 2 for g in gaps)


@pytest.mark.parametrize("name,data", [("virus.exe", b"MZ"), ("fake.pdf", b"<html>"), ("fake.docx", b"PK-not-a-zip")])
def test_unsafe_uploads_are_rejected(client, login, name, data):
    response = client.post("/api/documents", data={"title": "Bad file"}, files={"file": (name, data)}, headers=login("admin"))
    assert response.status_code == 422


# ---------- Reports ----------
@pytest.mark.parametrize("key", list(load_reports()))
def test_every_sql_report_returns_rows(client, login, key):
    report = client.get(f"/api/reports/{key}", headers=login("admin")).json()
    assert report["rows"], f"{key} is empty"
    assert len(report["columns"]) == len(report["rows"][0])


def test_reports_agree_with_the_api(client, login):
    admin = login("admin")
    report = client.get("/api/reports/status-counts", headers=admin).json()
    totals = dict(zip(report["columns"], report["rows"][0], strict=True))
    dashboard = client.get("/api/dashboard", headers=admin).json()["totals"]
    assert totals["total_tickets"] == dashboard["total"] == client.get("/api/tickets", headers=admin).json()["total"]
    assert totals["resolved_tickets"] == dashboard["resolved"]


@pytest.mark.parametrize("name", ["employee", "engineer", "admin"])
def test_dashboard_works_for_every_role(client, login, name):
    data = client.get("/api/dashboard", headers=login(name)).json()
    assert len(data["daily"]) == 30 and data["totals"]["total"] > 0


def test_retraining_uses_confirmed_tickets(client, login):
    admin = login("admin")
    text = {"title": "Barcode reader is dead", "description": "The barcode reader at the store does not light up."}
    for _ in range(2):  # the same text twice must count once
        ticket = new_ticket(client, login("employee"), **text)
        client.patch(f"/api/tickets/{ticket['id']}", json={"category": "Hardware"}, headers=admin)
    before = client.get("/api/ai/analytics", headers=admin).json()["live"]["confirmed"]
    metrics = client.post("/api/ai/retrain", headers=admin).json()
    assert before >= 2 and 1 <= metrics["confirmed_ticket_rows"] < before


def test_department_in_use_cannot_be_deleted(client, login):
    admin = login("admin")
    departments = {d["name"]: d["id"] for d in client.get("/api/departments", headers=admin).json()}
    assert client.delete(f"/api/departments/{departments['Finance']}", headers=admin).status_code == 409
    empty = client.post("/api/departments", json={"name": "Temporary"}, headers=admin).json()
    assert client.delete(f"/api/departments/{empty['id']}", headers=admin).status_code == 204
