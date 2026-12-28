"""Create the reporting views."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TICKET_DETAILS = """
CREATE VIEW vw_ticket_details AS
SELECT t.id AS ticket_id,
       CONCAT('RIQ-', LPAD(t.id, 5, '0')) AS ticket_number,
       t.title, t.category, t.priority, t.status, t.sla_breached,
       t.created_at, t.due_at, t.resolved_at,
       emp.full_name AS employee_name,
       eng.full_name AS engineer_name,
       d.name AS department_name
FROM tickets AS t
INNER JOIN users AS emp ON emp.id = t.employee_id      -- every ticket has an employee
LEFT JOIN users AS eng ON eng.id = t.engineer_id       -- the engineer can be missing
LEFT JOIN departments AS d ON d.id = t.department_id
"""

ENGINEER_PERFORMANCE = """
CREATE VIEW vw_engineer_performance AS
SELECT u.id AS engineer_id,
       u.full_name AS engineer_name,
       COUNT(t.id) AS total_tickets,
       SUM(CASE WHEN t.status IN ('resolved', 'closed') THEN 1 ELSE 0 END) AS resolved_tickets,
       SUM(CASE WHEN t.status IN ('open', 'in_progress', 'pending') THEN 1 ELSE 0 END) AS active_tickets,
       ROUND(AVG(TIMESTAMPDIFF(MINUTE, t.created_at, t.resolved_at)) / 60, 1) AS avg_resolution_hours
FROM users AS u
LEFT JOIN tickets AS t ON t.engineer_id = u.id
WHERE u.role = 'engineer'
GROUP BY u.id, u.full_name
"""

# RIGHT JOIN keeps departments that have no tickets.
DEPARTMENT_REPORT = """
CREATE VIEW vw_department_report AS
SELECT d.id AS department_id,
       d.name AS department_name,
       COUNT(t.id) AS total_tickets,
       COALESCE(SUM(CASE WHEN t.status IN ('open', 'in_progress', 'pending') THEN 1 ELSE 0 END), 0) AS active_tickets,
       COALESCE(SUM(CASE WHEN t.status IN ('resolved', 'closed') THEN 1 ELSE 0 END), 0) AS resolved_tickets,
       COALESCE(SUM(t.sla_breached), 0) AS breached_tickets,
       ROUND(AVG(TIMESTAMPDIFF(MINUTE, t.created_at, t.resolved_at)) / 60, 1) AS avg_resolution_hours
FROM tickets AS t
RIGHT JOIN departments AS d ON d.id = t.department_id
GROUP BY d.id, d.name
"""


def upgrade() -> None:
    for statement in (TICKET_DETAILS, ENGINEER_PERFORMANCE, DEPARTMENT_REPORT):
        op.execute(statement)


def downgrade() -> None:
    for name in ("vw_department_report", "vw_engineer_performance", "vw_ticket_details"):
        op.execute(f"DROP VIEW IF EXISTS {name}")
