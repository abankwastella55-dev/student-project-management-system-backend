# Student Project Management System — Backend

A simple FastAPI backend using **SQL Server LocalDB** stored procedures and JWT auth.

## Prerequisites

- **Python 3.10+**
- **SQL Server LocalDB** (already installed if you use Visual Studio / SSMS)
- **ODBC Driver 17 (or 18) for SQL Server**
  Check with: open "ODBC Data Sources (64-bit)" → Drivers tab.
  If missing: download from Microsoft (search "Microsoft ODBC Driver for SQL Server").

## Setup

1. **Create the database** in SSMS or sqlcmd:
   ```sql
   CREATE DATABASE StudentPMS;
   ```

2. **Run the schema and procedures** (use sqlcmd or paste into SSMS):
   ```bash
   sqlcmd -S "(localdb)\MSSQLLocalDB" -d StudentPMS -i sql/schema.sql
   sqlcmd -S "(localdb)\MSSQLLocalDB" -d StudentPMS -i sql/procedures.sql
   ```
   Both files are idempotent — re-running them does not touch your data.
   Use `sql/reset_database.sql` only when you want to wipe and start over.

3. **Configure environment**: copy `.env.example` to `.env` and edit if needed.

4. **Install dependencies**:
   ```bash
   pip install -e .
   ```

5. **Run the app**:
   ```bash
   uvicorn src.main:app --reload
   uv run uvicorn src.main:app --reload
   ```

6. Open Swagger docs at http://localhost:8000/docs

## Roles
- `Student` — propose projects, send messages, upload submissions.
- `Lecturer` — approve projects, create tasks, grade evaluations.
- `Admin` — delete projects, manage everything.

## Project layout
```
sql/                 -- schema.sql + procedures.sql (T-SQL)
src/
 ├── core/           -- config + JWT/bcrypt helpers
 ├── db/             -- aioodbc pool + stored-procedure wrappers
 ├── models/         -- Pydantic request/response models
 └── api/v1/         -- FastAPI routers
```
