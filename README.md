# ResolveIQ

An AI-powered IT helpdesk. Employees report problems, a trained model sorts them, and an assistant answers questions from your own documents.

**Built with:** React, Tailwind CSS, FastAPI, SQLAlchemy, MySQL 8.4, scikit-learn, Sentence Transformers, FAISS and LangChain.

## Run it on Windows 11

You need [Git](https://git-scm.com/), [Python 3.12](https://www.python.org/downloads/) and [Node.js 22 or newer](https://nodejs.org/).

```powershell
git clone https://github.com/dev-maanpatel/Khushil-2.git
cd Khushil-2
```

### 1. Prepare MySQL (once)

1. Double-click `setup_mysql.bat`. It downloads the official MySQL 8.4 ZIP (about 280 MB) into `ResolveIQ-MySQL` in your user folder. Administrator rights are not needed.
2. Double-click `start_mysql.bat`.
3. Do step 2 straight away, because it sets the root password.

Already have MySQL 8 on port 3306? Skip this step and use its root password in step 2.

MySQL Workbench is optional, for looking at the tables:

```powershell
winget install --id Oracle.MySQLWorkbench --exact --source winget
```

### 2. Set up the project (once)

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\setup_database.py
.venv\Scripts\alembic upgrade head
.venv\Scripts\python -m app.seed
cd ..\frontend
npm install
```

`setup_database.py` asks for the MySQL root password (choose a new one on a fresh install), creates `resolveiq_db` and writes `backend/.env`. The first seed downloads a language model of about 90 MB.

### 3. Start it (every time)

Double-click `start.bat`. It starts MySQL, the backend and the website, and opens http://localhost:5173.

| Address | What it is |
|---|---|
| http://localhost:5173 | Website |
| http://localhost:8000/docs | Swagger API documentation |
| localhost:3306 | MySQL |

## Demo accounts

The password for all of them is `Demo@12345`. The sign-in page can fill them in for you.

| Role | Email |
|---|---|
| Employee | employee@resolveiq.example.com |
| Engineer | engineer@resolveiq.example.com |
| Admin | admin@resolveiq.example.com |

Do not use these accounts on a public server.

## What it does

| Feature | How it works | Code |
|---|---|---|
| Ticket category | TF-IDF and Logistic Regression | `backend/app/ai/classifier.py` |
| Ticket priority | Written rules that show their reason | `backend/app/ai/priority.py` |
| Duplicate tickets | TF-IDF and cosine similarity | `backend/app/ai/similarity.py` |
| Knowledge assistant | FAISS search, then an answer with sources | `backend/app/ai/rag.py` |
| Engineer suggestion | Skill, workload and experience score | `backend/app/services/assignment.py` |
| SLA monitor | Checks deadlines every minute and alerts people | `backend/app/services/sla.py` |
| Human approval | AI suggestions wait for an engineer or admin | `backend/app/routers/tickets.py` |
| Knowledge gaps | Lists questions that had no matching document | AI analytics page |
| SQL reports | 10 MySQL queries, shown with their results | `backend/app/sql/reports.sql` |

## OpenAI key (optional)

Without a key, ResolveIQ runs in demo mode: the assistant quotes the best matching document sections. To have OpenAI write the answers, set `OPENAI_API_KEY` in `backend/.env` and restart the backend. Questions and matching document text are then sent to OpenAI.

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest
```

The tests use a separate database, `resolveiq_test`, which is created and deleted automatically.

**Postman:** choose **Import** and enter `http://localhost:8000/openapi.json` while the backend is running.

## Docker (optional)

```powershell
copy .env.docker.example .env
docker compose up --build
```

Change both values in `.env` first. The Docker files have not been run yet, because Docker was not installed on the development computer.

## Known limits

- The classifier has 315 training tickets, all written for this project. Real tickets will score lower than the test accuracy until staff confirm more of them and an admin retrains the model.
- The FAISS index lives inside the backend process, so run one backend worker.
- Notifications appear inside the app. No email is sent.
- Scanned PDFs are rejected, because there is no text recognition.
- The SLA clock keeps running while a ticket is pending.

## More

- [Database design and ER diagram](docs/DATABASE.md)
