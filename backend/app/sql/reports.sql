-- ResolveIQ SQL reports.
-- The Reports page runs these exact queries. You can also run them in MySQL Workbench.
-- Each report starts with "-- report:" and the format is: key | title | what it teaches

USE resolveiq_db;

-- report: employee-departments | Employees with their departments | INNER JOIN, ORDER BY
SELECT u.full_name, u.email, u.role, d.name AS department
FROM users AS u
INNER JOIN departments AS d ON d.id = u.department_id
ORDER BY d.name, u.full_name;

-- report: ticket-people | Tickets with employee and engineer | VIEW built with INNER JOIN and LEFT JOIN
SELECT ticket_number, title, status, priority, employee_name, department_name,
       COALESCE(engineer_name, 'Unassigned') AS engineer_name
FROM vw_ticket_details
ORDER BY ticket_id DESC
LIMIT 100;

-- report: top-department | Department with the most tickets | Subquery with MAX, GROUP BY, HAVING
SELECT d.name AS department, COUNT(t.id) AS ticket_count
FROM departments AS d
INNER JOIN tickets AS t ON t.department_id = d.id
GROUP BY d.id, d.name
HAVING COUNT(t.id) = (
    SELECT MAX(totals.ticket_count)
    FROM (SELECT COUNT(*) AS ticket_count
          FROM tickets
          WHERE department_id IS NOT NULL
          GROUP BY department_id) AS totals
);

-- report: resolution-time | Ticket resolution time by priority | AVG, MIN, MAX, TIMESTAMPDIFF
SELECT priority,
       COUNT(*) AS resolved_tickets,
       ROUND(AVG(TIMESTAMPDIFF(MINUTE, created_at, resolved_at)) / 60, 1) AS avg_hours,
       ROUND(MIN(TIMESTAMPDIFF(MINUTE, created_at, resolved_at)) / 60, 1) AS fastest_hours,
       ROUND(MAX(TIMESTAMPDIFF(MINUTE, created_at, resolved_at)) / 60, 1) AS slowest_hours
FROM tickets
WHERE resolved_at IS NOT NULL
GROUP BY priority
ORDER BY FIELD(priority, 'critical', 'high', 'medium', 'low');

-- report: top-engineer | Engineers with the most resolved tickets | VIEW, subquery (ties are all shown)
SELECT engineer_name, resolved_tickets, active_tickets, avg_resolution_hours
FROM vw_engineer_performance
WHERE resolved_tickets > 0
  AND resolved_tickets = (SELECT MAX(resolved_tickets) FROM vw_engineer_performance);

-- report: status-counts | Open, pending and resolved tickets | SUM with CASE
SELECT COUNT(*) AS total_tickets,
       COALESCE(SUM(CASE WHEN status IN ('open', 'in_progress') THEN 1 ELSE 0 END), 0) AS open_tickets,
       COALESCE(SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END), 0) AS pending_tickets,
       COALESCE(SUM(CASE WHEN status IN ('resolved', 'closed') THEN 1 ELSE 0 END), 0) AS resolved_tickets
FROM tickets;

-- report: critical-breaches | Critical tickets that breached their SLA | WHERE with AND/OR, LEFT JOIN
SELECT CONCAT('RIQ-', LPAD(t.id, 5, '0')) AS ticket_number, t.title, t.status,
       COALESCE(e.full_name, 'Unassigned') AS engineer_name, t.due_at,
       ROUND(TIMESTAMPDIFF(MINUTE, t.due_at, COALESCE(t.resolved_at, UTC_TIMESTAMP())) / 60, 1) AS hours_late
FROM tickets AS t
LEFT JOIN users AS e ON e.id = t.engineer_id
WHERE t.priority = 'critical'
  AND t.due_at < COALESCE(t.resolved_at, UTC_TIMESTAMP())
ORDER BY hours_late DESC;

-- report: never-created | Employees who never created a ticket | LEFT JOIN with IS NULL
SELECT u.full_name, u.email, u.created_at AS joined_at
FROM users AS u
LEFT JOIN tickets AS t ON t.employee_id = u.id
WHERE u.role = 'employee' AND t.id IS NULL
ORDER BY u.full_name;

-- report: monthly-trend | Monthly ticket trend | DATE_FORMAT, GROUP BY
SELECT DATE_FORMAT(created_at, '%Y-%m') AS month,
       COUNT(*) AS created_tickets,
       SUM(CASE WHEN resolved_at IS NOT NULL THEN 1 ELSE 0 END) AS resolved_so_far,
       SUM(sla_breached) AS breached_tickets
FROM tickets
GROUP BY DATE_FORMAT(created_at, '%Y-%m')
ORDER BY month;

-- report: department-report | Department-wise report | VIEW built with RIGHT JOIN
SELECT department_name, total_tickets, active_tickets, resolved_tickets, breached_tickets, avg_resolution_hours
FROM vw_department_report
ORDER BY total_tickets DESC, department_name;
