# Database design

MySQL 8.4, InnoDB and utf8mb4. There are 15 tables and 3 views. Alembic creates all of them.

`document_chunks.id` is also the vector ID in FAISS. That is how a search result finds its document and page.

## ER diagram

```mermaid
erDiagram
    departments |o--o{ users : department_id
    users |o--o{ audit_logs : user_id
    users ||--o{ chat_sessions : user_id
    users |o--o{ knowledge_documents : uploaded_by
    users ||--o{ tickets : employee_id
    users |o--o{ tickets : engineer_id
    departments |o--o{ tickets : department_id
    tickets ||--o| ai_predictions : ticket_id
    tickets ||--o{ ai_recommendations : ticket_id
    users |o--o{ ai_recommendations : engineer_id
    users |o--o{ ai_recommendations : reviewed_by
    chat_sessions ||--o{ chat_messages : session_id
    knowledge_documents ||--o{ document_chunks : document_id
    users ||--o{ notifications : user_id
    tickets |o--o{ notifications : ticket_id
    tickets ||--o{ ticket_comments : ticket_id
    users ||--o{ ticket_comments : user_id
    tickets ||--o{ ticket_events : ticket_id
    users |o--o{ ticket_events : user_id
    users ||--o{ feedback : user_id
    chat_messages ||--o{ feedback : message_id
    departments {
        INT id PK
        VARCHAR name UK
        VARCHAR description
        DATETIME created_at
    }
    sla_policies {
        INT id PK
        ENUM priority UK
        INT response_minutes
        INT resolution_minutes
    }
    users {
        INT id PK
        VARCHAR full_name
        VARCHAR email UK
        VARCHAR password_hash
        ENUM role
        INT department_id FK
        JSON skills
        BOOLEAN is_active
        DATETIME created_at
    }
    audit_logs {
        INT id PK
        INT user_id FK
        VARCHAR action
        VARCHAR entity_type
        INT entity_id
        VARCHAR details
        VARCHAR ip_address
        DATETIME created_at
    }
    chat_sessions {
        INT id PK
        INT user_id FK
        VARCHAR title
        DATETIME created_at
        DATETIME updated_at
    }
    knowledge_documents {
        INT id PK
        VARCHAR title
        VARCHAR file_name
        VARCHAR stored_name UK
        ENUM file_type
        INT file_size
        ENUM category
        INT uploaded_by FK
        DATETIME created_at
    }
    tickets {
        INT id PK
        VARCHAR title
        TEXT description
        ENUM category
        ENUM priority
        ENUM status
        INT employee_id FK
        INT engineer_id FK
        INT department_id FK
        TEXT resolution
        DATETIME due_at
        DATETIME first_response_at
        DATETIME resolved_at
        BOOLEAN sla_breached
        DATETIME escalated_at
        DATETIME created_at
        DATETIME updated_at
    }
    ai_predictions {
        INT id PK
        INT ticket_id FK,UK
        ENUM predicted_category
        DECIMAL confidence
        ENUM predicted_priority
        VARCHAR priority_reason
        ENUM confirmed_category
        VARCHAR model_version
        DATETIME created_at
    }
    ai_recommendations {
        INT id PK
        INT ticket_id FK
        ENUM kind
        TEXT content
        JSON details
        INT engineer_id FK
        VARCHAR mode
        ENUM status
        INT reviewed_by FK
        DATETIME reviewed_at
        DATETIME created_at
    }
    chat_messages {
        INT id PK
        INT session_id FK
        ENUM role
        LONGTEXT content
        JSON sources
        DECIMAL top_score
        VARCHAR mode
        BOOLEAN is_knowledge_gap
        DATETIME created_at
    }
    document_chunks {
        INT id PK
        INT document_id FK
        INT chunk_index
        INT page_number
        LONGTEXT content
    }
    notifications {
        INT id PK
        INT user_id FK
        INT ticket_id FK
        VARCHAR title
        VARCHAR message
        BOOLEAN is_read
        DATETIME created_at
    }
    ticket_comments {
        INT id PK
        INT ticket_id FK
        INT user_id FK
        TEXT body
        BOOLEAN is_internal
        DATETIME created_at
    }
    ticket_events {
        INT id PK
        INT ticket_id FK
        INT user_id FK
        VARCHAR event_type
        VARCHAR old_value
        VARCHAR new_value
        DATETIME created_at
    }
    feedback {
        INT id PK
        INT user_id FK
        INT message_id FK
        BOOLEAN is_helpful
        VARCHAR comment
        DATETIME created_at
    }
```

## Delete rules

| Rule | Where | Reason |
|---|---|---|
| CASCADE | Ticket to its comments, events and AI rows. Document to its chunks. | These rows mean nothing without their parent. |
| RESTRICT | Department to users and tickets. Employee to tickets. | MySQL refuses to delete data that is still used. |
| SET NULL | Engineer on a ticket. User on an audit log. | The history stays after the person is gone. |

## Indexes

| Table | Columns |
|---|---|
| users | role, is_active |
| audit_logs | action |
| audit_logs | created_at |
| tickets | category |
| tickets | created_at |
| tickets | employee_id, created_at |
| tickets | engineer_id, status |
| tickets | priority |
| tickets | status, due_at |
| ai_recommendations | status, kind |
| chat_messages | is_knowledge_gap, created_at |
| notifications | user_id, is_read |

MySQL also creates an index for every foreign key and unique column.

## Views

| View | Shows | SQL to notice |
|---|---|---|
| vw_ticket_details | Tickets with employee, engineer and department names | INNER JOIN and LEFT JOIN |
| vw_engineer_performance | Workload and resolution time for each engineer | CASE, SUM, AVG |
| vw_department_report | Ticket totals for each department | RIGHT JOIN keeps departments with no tickets |

## Transactions

Creating a ticket writes the ticket, its AI prediction, timeline event, notifications and audit log in one transaction. If one INSERT fails, MySQL saves none of them.

Changing a ticket first runs `SELECT ... FOR UPDATE`. Two engineers therefore cannot claim the same ticket.
