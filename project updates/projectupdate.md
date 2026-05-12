# Student Project Management System — Project Update Log & Setup Guide

> **Note for Claude / future contributors:** This file MUST be kept current. Whenever you change code anywhere in `student-project-ms/` (backend) or `student-project/` (frontend), append an entry to the **Change Log** at the bottom and update any affected section above. Treat it as the single source of truth for "what does this system do today and how do I run it."

---

## 1. What this system is

A small web app where **students** propose final-year projects, **lecturers** supervise/approve them, and both sides communicate via group + direct chat and share files.

There are two codebases in `Backend codes/`:

| Folder | What it is | Stack |
| --- | --- | --- |
| `student-project-ms/` | Backend API | FastAPI · Python · SQL Server LocalDB · JWT |
| `student-project/` | Frontend dashboard | Next.js 16 · React 19 · TypeScript · Tailwind v4 · Radix UI |

Both run side-by-side in development: backend on `:8000`, frontend on `:3000`.

---

## 2. Domain model (mental picture)

- A **User** has a `UserRole`: `Student`, `Lecturer`, or `Admin`.
- A **Student** has at most one `Users.SupervisorId` (FK → Users) — their assigned lecturer. Admin-managed. **One lecturer can supervise many students; one student has at most one lecturer.**
- A **Project** is the unit that acts as a "group": one `SupervisorId` (the lecturer) and many `ProjectMembers` (the students). The project's supervisor and the student's `Users.SupervisorId` are independent fields — a project can pick any lecturer regardless of the student's assigned supervisor (this matches the original design where projects existed before the admin assignment feature).
- A **Project** has an optional `GithubUrl` — just a text field that displays as a clickable link. (No GitHub API calls — this is intentional, kept simple.)
- **Messages** target exactly one of three things: `ProjectId` (project group chat), `RecipientId` (direct message), or `SupervisorGroupId` (a lecturer's whole cohort — the lecturer + every student where `Users.SupervisorId = lecturer's UserId`). Enforced by the `CK_Messages_Target` CHECK constraint. **Admin never sees message bodies** — only aggregate counts via `/Admin/MessageStats`.
- **Submissions** are file uploads tied to a project. Files live on disk in `student-project-ms/uploads/`.
- **Tasks** can be tied to a project (`ProjectId` set) or assigned directly by a lecturer to one or more of their students (`ProjectId NULL`, `AssignedToUserId` set). The "Assign Task" UI on the lecturer side creates one row per recipient.
- **Meetings** belong to a lecturer. `StudentId IS NULL` means a cohort meeting (every supervised student sees it); a non-null `StudentId` makes it a 1-on-1.
- **Unread / "seen" state.** Three nullable timestamps on `Users` — `LastSeenMessagesAt`, `LastSeenMeetingsAt`, `LastSeenTasksAt`. NULL means the user has never opened that surface, so everything is unread. Each timestamp is bumped to `NOW()` when the user lands on the relevant page (dashboard for tasks+meetings, messages page for messages).

---

## 3. How frontend and backend link together

```
Browser (localhost:3000)
   │   fetch with Authorization: Bearer <jwt>
   ▼
Next.js dev server  ──►  FastAPI (localhost:8000)
                              │
                              ▼
                         SQL Server LocalDB (StudentPMS)
                              │
                              ▼
                         dbo.* tables + sp_* stored procedures
```

- **API base URL** is set on the frontend via `NEXT_PUBLIC_API_URL` in `student-project/.env` (default `http://localhost:8000`).
- **CORS** is enabled on the backend for `http://localhost:3000` and `http://127.0.0.1:3000` (configured in `src/core/config.py` → `CORS_ORIGINS`).
- **Auth** is JWT. After login, the token is stored in `localStorage` under `token` (also `userId` and `userRole`). `lib/api-client.ts` injects it as `Authorization: Bearer …` on every request.
- **All DB writes go through stored procedures.** Python never runs raw `INSERT/UPDATE/DELETE` — only `EXEC sp_…`. New mutations require a new procedure in `sql/procedures.sql` and a wrapper in `src/db/procedures.py`.

---

## 4. First-time setup

### 4.1 Prerequisites

- Python 3.10+
- Node.js 20+ (for the frontend) and `npm` (or `pnpm`)
- SQL Server LocalDB (ships with Visual Studio / SSMS)
- ODBC Driver 17 or 18 for SQL Server
- `uv` (recommended) or plain `pip`

### 4.2 Database

**All four day-to-day SQL files are idempotent — re-running them does NOT delete data.** The only destructive script is `sql/reset_database.sql`, which is opt-in.

```powershell
# Create the DB (one-off)
sqlcmd -S "(localdb)\MSSQLLocalDB" -Q "CREATE DATABASE StudentPMS;"

$BACKEND = "C:\my_project\work\Student Project Management System\Backend codes\student-project-ms"

# Apply schema (creates tables only if missing — never drops/empties them)
sqlcmd -S "(localdb)\MSSQLLocalDB" -d StudentPMS -i "$BACKEND\sql\schema.sql"

# Apply procedures (CREATE OR ALTER — never touches data)
sqlcmd -S "(localdb)\MSSQLLocalDB" -d StudentPMS -i "$BACKEND\sql\procedures.sql"

# Apply the patch (only ADDs columns — never drops). Safe to re-run.
sqlcmd -S "(localdb)\MSSQLLocalDB" -d StudentPMS -i "C:\my_project\work\Student Project Management System\Backend codes\add_github_url.sql"

# Seed the default admin user (admin@admin.com / 1234567890). Idempotent — only inserts if missing.
sqlcmd -S "(localdb)\MSSQLLocalDB" -d StudentPMS -i "$BACKEND\sql\seed_admin.sql"
```

**Default admin login:** `admin@admin.com` / `1234567890` (created by `sql/seed_admin.sql`).

**To wipe and start over** (rare — use only when you want to lose all data):
```powershell
sqlcmd -S "(localdb)\MSSQLLocalDB" -d StudentPMS -i "$BACKEND\sql\reset_database.sql"
# then re-run the four scripts above
```

### 4.3 Backend

```powershell
cd "C:\my_project\work\Student Project Management System\Backend codes\student-project-ms"
# Copy env config
Copy-Item .env.example .env   # then edit if your DB connection or JWT secret differs
# Install + run
uv sync                        # or: pip install -e .
uv run uvicorn src.main:app --reload
```

API will be at http://localhost:8000. Swagger docs at http://localhost:8000/docs.

### 4.4 Frontend

```powershell
cd "C:\my_project\work\Student Project Management System\Backend codes\student-project"
# Make sure .env points at the backend
# Contents: NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev
```

Open http://localhost:3000 and sign up.

---

## 5. Backend layout

```
student-project-ms/
├── sql/
│   ├── schema.sql        # Tables, constraints, triggers (DROPs first — fresh-DB only)
│   └── procedures.sql    # All sp_* stored procedures (CREATE OR ALTER — safe to re-run)
├── src/
│   ├── main.py           # FastAPI app + CORS + router wiring + /uploads static mount
│   ├── core/
│   │   ├── config.py     # Pydantic Settings: DATABASE_URL, JWT_*, UPLOAD_DIR, CORS_ORIGINS
│   │   └── security.py   # bcrypt hash/verify + JWT encode/decode
│   ├── db/
│   │   ├── session.py    # aioodbc connection pool
│   │   └── procedures.py # Thin async wrappers around EXEC sp_*
│   ├── models/           # Pydantic request/response models (one file per resource)
│   └── api/
│       ├── deps.py       # get_current_user / require_roles JWT deps
│       └── v1/           # FastAPI routers (one file per resource)
└── uploads/              # File uploads land here (mounted at /uploads)
```

### 5.1 Endpoints (current)

Auth & Users
- `POST /UserAuth/Register` — JSON body, returns the new user (no token)
- `POST /UserAuth/Login` — OAuth2 form (`username` + `password`), returns JWT
- `GET  /UserAuth/Profile` — current user
- `GET  /UserAuth/Lecturers` — list lecturers (auth required)
- `GET  /UserAuth/Me/Unread` — `{NewMessages, NewMeetings, NewTasks}` for the caller
- `POST /UserAuth/Me/MarkSeen/{category}` — `category` ∈ `messages|meetings|tasks`. Bumps the corresponding `LastSeen*At` timestamp. 422 on invalid category.
- `GET  /UserAuth/` — list all users (Admin only)
- `GET  /UserAuth/{user_id}`, `PUT /UserAuth/{user_id}`, `DELETE /UserAuth/{user_id}` — admin/self

Projects
- `POST   /Projects/Propose` — student creates a proposal (auto-adds them as lead member)
- `GET    /Projects` — list (optional `?status=`); returns all projects
- `GET    /Projects/Mine` — projects the current user is a member of (with supervisor name)
- `GET    /Projects/Supervised` — projects the current lecturer supervises (with supervisor name)
- `GET    /Projects/{id}` — single project
- `GET    /Projects/{id}/Members` — member list with FullName, Email, IndexNumber, IsLead
- `PATCH  /Projects/{id}/Status` — Lecturer/Admin: Approved | Rejected | Active | Completed
- `PATCH  /Projects/{id}/Github` — set/clear the GitHub URL (any project member or Admin)
- `PATCH  /Projects/{id}` — body `{ProjectTitle?, Description?, GithubUrl?}` — partial update of a project's editable details (any project member or Admin). Send `GithubUrl: ""` to clear it.
- `PATCH  /Projects/{id}/Score` — body `{LecturerScore?, LecturerReview?}` — supervisor (or Admin) only. Score is 0–100 or `-1` to clear; empty-string review clears the review. Stamps `ScoredAt`.
- `POST   /Projects/{id}/Members` — add a student to the project
- `DELETE /Projects/{id}` — Admin

Tasks (project tasks, not Claude TaskList)
- `POST  /Tasks` — single-task create. `ProjectId` is now optional (Lecturer/Admin)
- `POST  /Tasks/Assign` — body `{StudentIds:[], TaskTitle, TaskDescription}` — creates one row per student, no project. Lecturer must supervise every listed student (Admin bypasses).
- `GET   /Tasks/Mine` — every task visible to the caller (assigned to them, on a project they belong to, or supervised projects)
- `GET   /Projects/{id}/Tasks` · `PUT /Tasks/{id}` · `POST /Milestones`

Meetings
- `POST /Meetings` (Lecturer/Admin) — body `{StudentId?, Title, Description?, ScheduledAt}`. Omitting `StudentId` makes it a cohort meeting. 403 if `StudentId` is not a student supervised by the caller.
- `GET  /Meetings/Mine` — meetings the caller can see: lecturer sees their own; student sees their 1-on-1s plus their supervisor's cohort meetings.

Messages (project group chat + DMs + cohort group)
- `POST /Messages` — body `{ProjectId | RecipientId | SupervisorGroupId, Content}` (exactly one target)
- `GET  /Messages/Project/{project_id}` — project group chat history (must be member)
- `GET  /Messages/Direct/{user_id}` — DM history between current user and `user_id`
- `GET  /Messages/Supervisor/{lecturer_id}` — cohort thread between the lecturer and all assigned students. 403 if caller is neither the lecturer nor an assigned student (enforced by `sp_GetSupervisorGroupMessages`).
- `GET  /Messages/{message_id}` · `PUT /Messages/{message_id}` · `DELETE /Messages/{message_id}`
- `GET  /Messages` — Admin only: every message

Submissions (file sharing)
- `POST   /Submissions` — multipart: `ProjectId` (form), `file_upload` (file), `SubmissionUrl`, `Comments`
- `GET    /Submissions?ProjectId=…` — list (members only; Admin sees all)
- `GET    /Submissions/{id}` · `PUT /Submissions/{id}` · `DELETE /Submissions/{id}`
- `GET    /uploads/{filename}` — static file download

Evaluations & Rubrics — `/Evaluations`, `/Rubrics` (CRUD; Lecturer/Admin)

Admin (all require `Admin` role)
- `GET   /Admin/Stats` — counts: students, lecturers, admins, projects (total/active/pending), files, unassigned students
- `GET   /Admin/Students` — every student with their assigned lecturer (or null)
- `GET   /Admin/Lecturers` — every lecturer with `StudentCount`
- `GET   /Admin/Lecturers/{lecturer_id}/Students` — students directly assigned via `Users.SupervisorId` (admin cohort assignment)
- `GET   /Admin/Lecturers/{lecturer_id}/Groups` — every project the lecturer supervises, each with full member roster. Used by the admin's Lecturer drilldown.
- `PATCH /Admin/Students/{student_id}/Supervisor` — body `{LecturerId | null}`. 400 if LecturerId is not a Lecturer.
- `GET   /Admin/Activities?limit=…` — system activity feed (project creates / status changes / file uploads). **Never returns message content.**
- `GET   /Admin/MessageStats` — per-pair `{StudentId, LecturerId, MessageCount, LastMessageAt}`. **Counts only — no bodies.**

Lecturer view (`Lecturer` or `Admin` role)
- `GET   /Lecturer/Students` — every student where `Users.SupervisorId = current lecturer`. Includes `ProjectCount`, `SubmissionCount`, `LatestGithubUrl` (the most recent project's URL).
- `GET   /Lecturer/Students/{student_id}` — student detail: `{Student, Projects, Submissions}`. Returns 403 if the student isn't assigned to the calling lecturer (`sp_GetStudentDetailForLecturer` THROWs 50201).
- `GET   /Lecturer/Students/{student_id}/Tasks` — read-only list of tasks visible to that student (assigned-to or in-their-projects). 403 if the student isn't assigned to the caller.
- `GET   /Lecturer/Students/{student_id}/Meetings` — read-only list of meetings visible to that student (1-on-1s + their supervisor's cohort meetings). 403 if not assigned.
- `PATCH /Submissions/{id}/Feedback` — body `{LecturerFeedback}`. Authorised if the lecturer supervises either the project or the student. Updates `LecturerFeedback` + `FeedbackAt`.

Note: `GET /Projects/{id}/Members` was loosened so the project's supervising lecturer can call it (previously: members + Admin only).

### 5.2 Database tables (current)

`Users`, `Projects`, `ProjectMembers`, `Milestones`, `Tasks`, `Submissions`, `Messages`, `GradingRubrics`, `Evaluations`, `Notifications`. `UpdatedAt` is auto-maintained on every table by `AFTER UPDATE` triggers. Full DDL is in `sql/schema.sql`.

Columns added beyond the original schema (already covered by `add_github_url.sql`):
- `Users.IndexNumber NVARCHAR(50) NULL`
- `Projects.GithubUrl NVARCHAR(500) NULL`
- `Submissions.SubmissionUrl NVARCHAR(500) NULL`, `Submissions.Comments NVARCHAR(MAX) NULL`, `Submissions.FileUrl` made nullable

---

## 6. Frontend layout

```
student-project/
├── app/                          # Next.js App Router
│   ├── login/page.tsx            # POST /UserAuth/Login (form-data), saves JWT
│   ├── signup/page.tsx           # POST /UserAuth/Register
│   ├── dashboard/page.tsx        # Student dashboard
│   ├── lecturer/dashboard/page.tsx
│   ├── admin/                    # Admin pages (analytics, users, settings)
│   ├── projects/page.tsx         # List + propose modal
│   ├── messages/page.tsx         # Group + DM chat (3s polling)
│   ├── files/page.tsx            # Upload + list + download
│   ├── tasks/page.tsx            # Project tasks
│   └── grades/page.tsx           # Mocked — not yet wired to backend
├── lib/
│   ├── api-client.ts             # apiFetch wrapper + login/logout helpers
│   └── utils.ts
├── hooks/
│   ├── use-auth.ts               # Loads /UserAuth/Profile from JWT
│   ├── use-mobile.ts
│   └── use-toast.ts
├── components/
│   ├── ui/                       # shadcn-style primitives
│   ├── custom/                   # GlassCard, StatCard, ActionCard, Badge, etc.
│   └── layout/                   # MainLayout, Sidebar, Header
└── .env                          # NEXT_PUBLIC_API_URL=http://localhost:8000
```

### 6.1 Auth flow

1. User submits the **login** form → `lib/api-client.ts::login` POSTs `username` + `password` as form-data to `/UserAuth/Login`.
2. Backend returns `{access_token, UserId, UserRole}`. The client stores all three in `localStorage`.
3. Subsequent requests go through `apiFetch`, which reads the token and attaches `Authorization: Bearer …`.
4. **Signup auto-logs-in:** after a successful `POST /UserAuth/Register`, `app/signup/page.tsx` immediately calls the same `login` helper with the just-entered credentials and routes to `/dashboard` (Student), `/lecturer/dashboard` (Lecturer), or `/admin/dashboard` (Admin).
5. `useAuth()` calls `/UserAuth/Profile` on mount; if the call 401s the user is logged out and routed to `/login`.
6. **Logout** is wired by `components/layout/main-layout.tsx`. It provides a default `onLogout` handler (clears `localStorage` via `lib/api-client.ts::logout` and pushes `/login`) so the sidebar's Logout button works on every page without any per-page wiring.

### 6.2 Page → endpoint map

| Page | Reads | Writes |
| --- | --- | --- |
| `dashboard` (student) | `/Projects/Mine`, `/Projects/{id}/Members`, `/Tasks/Mine`, `/Meetings/Mine` | `PATCH /Projects/{id}/Github` |
| `lecturer/dashboard` | `/Projects/Supervised`, `/Projects/{id}/Members` | `PATCH /Projects/{id}/Status` |
| `projects` | `/Projects/Mine` (student), `/Projects/Supervised` (lecturer), `/Projects` (admin), `/UserAuth/Lecturers` | `POST /Projects/Propose` then multipart `POST /Submissions` per attached file (Create); `PATCH /Projects/{id}` then multipart `POST /Submissions` per new file (Edit, student only) |
| `messages` | `/Projects/Mine` or `Supervised`, `/Projects/{id}/Members`, `/UserAuth/Lecturers`, `/Messages/Project/{id}`, `/Messages/Direct/{user_id}`, `/Messages/Supervisor/{lecturer_id}` (all polled every 3s) | `POST /Messages` |
| `files` | `/Projects/Mine` or `Supervised`, `/Submissions?ProjectId=…` | multipart `POST /Submissions`, multipart `PUT /Submissions/{id}` (inline edit), `DELETE /Submissions/{id}` |
| `tasks` | `/Projects/Mine` or `Supervised`, `/Projects/{id}/Tasks` | (CRUD pending) |
| `admin/dashboard` | `/Admin/Stats`, `/Admin/Activities` | — |
| `admin/users` | `/Admin/Students`, `/Admin/Lecturers`, `/Admin/Lecturers/{id}/Students` | `PATCH /Admin/Students/{id}/Supervisor` |
| `lecturer/students` | `/Lecturer/Students` | `POST /Tasks/Assign`, `POST /Meetings` |
| `lecturer/students/[studentId]` | `/Lecturer/Students/{id}` (student + projects + submissions), `/Lecturer/Students/{id}/Tasks`, `/Lecturer/Students/{id}/Meetings`, `/Projects/{id}/Members` per project | `PATCH /Submissions/{id}/Feedback` (only writeable thing on this page; everything else is read-only) |
| `grades` | `/Projects/Mine`, `/Submissions?ProjectId=…` per project | — (read-only listing of per-project + per-file marks; no aggregate grade) |

---

## 7. Adding new functionality (the recipe)

When you add a new piece of behaviour, follow this order so the layers stay aligned:

1. **DB column changes** → put them in `add_github_url.sql` style: an idempotent `IF COL_LENGTH(...) IS NULL ALTER TABLE ...`. Also update `sql/schema.sql` so fresh setups match.
2. **Stored procedure** → add `CREATE OR ALTER PROCEDURE sp_<Name>` at the bottom of `sql/procedures.sql`. End it with a `SELECT` so the Python wrapper can `fetchone`.
3. **Python wrapper** → add an async function in `src/db/procedures.py` that just `EXEC`s the new procedure.
4. **Pydantic model** → add request/response shapes in `src/models/<resource>.py`.
5. **Endpoint** → add to the relevant router in `src/api/v1/`. Use `Depends(get_current_user)` or `Depends(require_roles("…"))`.
6. **Frontend call** → use `apiFetch('/Path', { method, body })`. JSON bodies must be `JSON.stringify`'d. For file uploads use raw `fetch` with `FormData` and the `Authorization` header (see `app/files/page.tsx`).
7. **Update this file** — add a Change Log entry below.

---

## 8. Common gotchas

- **CORS error in browser** but `curl` works → backend wasn't restarted after the CORS middleware was added. Stop and restart `uvicorn`.
- **`Invalid column name 'IndexNumber'` (or similar) on register** → run `add_github_url.sql` to bring the existing DB up to current schema.
- **`401 Invalid or expired token`** → JWT expired (default 24h) or `JWT_SECRET` changed. Logging out and back in fixes it.
- **"User not found" on profile fetch + auto-redirect to /login** → the JWT in `localStorage` points to a UserId that no longer exists in `dbo.Users` (DB was reseeded, user was deleted, or different DB instance). `useAuth` now shows a toast saying so before redirecting. Fix: log in again with valid credentials. Re-seed admin via `sql/seed_admin.sql` if the table got emptied.
- **Buttons "do nothing" / no toast feedback** → make sure `<Toaster />` from `sonner` is mounted in `app/layout.tsx`. Without it, every `toast.success/error` call is silent and the UI will *appear* broken even when requests succeed.
- **A page spins forever after login or with a stale token** → the data-fetch effect bailed early on `if (!user) return` without flipping its local `loading` state to `false`. If `useAuth` finishes with `user=null` (token references a deleted user, or auth-fetch failed), the page is stuck. Every page now uses `if (!user) { if (!authLoading) setLoading(false); return }` and includes `authLoading` in the effect's dependency array so the effect re-runs when auth resolves.
- **`Cannot read properties of null (reading 'UserRole')` after the spin-forever fix** → side effect of stopping the spinner: when auth resolves with `user=null`, the page renders and tries to read `user.UserRole`. Two-part fix: `useAuth` now also redirects to `/login` when `localStorage.token` is missing (not only on profile-fetch failure), and every page that reads `user.*` includes `if (!user) return null` immediately after the spinner check so the brief moment before navigation doesn't crash.
- **`/Projects/Mine` is empty for a brand-new student** → they have no `ProjectMembers` row yet. Either propose a project (which adds them as the lead member) or have a lecturer add them via `POST /Projects/{id}/Members`.
- **Login form must be `application/x-www-form-urlencoded`**, not JSON — it uses FastAPI's `OAuth2PasswordRequestForm`. The frontend already sends `FormData` correctly; if you write a new client, don't `JSON.stringify` it.
- **A second `uvicorn` won't start on port 8000** if one is already running. Stop the first or use `--port 8001`.

---

## 9. Things still mocked / not yet wired

- `app/lecturer/grading/`, `app/lecturer/proposals/`, `app/lecturer/students/` — not yet inspected.
- `app/admin/analytics/`, `app/admin/settings/` — files exist but are pure mock; **removed from the admin sidebar nav** so they no longer appear by default. Re-add to `components/layout/sidebar.tsx::adminNav` if you wire them up.
- The "View Details" button on the projects page does nothing.
- "Forgot password?" link points nowhere.
- File-storage size meter on `app/files/page.tsx` is hard-coded "12.4 MB".

If you implement any of the above, move it from this list and add a Change Log entry.

---

## 10. Change Log

Newest first. Each entry: date · author · summary · file paths touched.

### 2026-05-08 — Claude (Opus 4.7) — Admin: lecturer drilldown shows their groups (projects) + members
**What it is**
A lecturer can supervise many projects (a "group"), and each project has its own student members. The admin's Lecturer tab now reflects that hierarchy: clicking a lecturer expands to show every project they supervise with the full member roster of each project — instead of the previous flat list of students directly assigned via `Users.SupervisorId`.

The two concepts (assigned-supervisor count vs. group count) are now both displayed as side-by-side badges on each lecturer row:
- "N groups" — count of `Projects` where `SupervisorId = lecturer.UserId`.
- "N supervised students" — count of `Users` where `Users.SupervisorId = lecturer.UserId` (admin-managed cohort assignment, used elsewhere for cohort meetings, "My Students", etc.).

**Backend**
- `sql/procedures.sql`:
  - `sp_GetLecturersForAdmin` extended with a new `GroupCount` column (correlated subquery on `Projects.SupervisorId`).
  - New `sp_GetLecturerGroups @LecturerId` — one row per (project, member). Returns project columns plus `MembershipId`, `IsLead`, and the joined member fields (`StudentId`, `MemberFullName`, `MemberEmail`, `MemberIndexNumber`). Projects with no members come back as a single row with NULL member columns; the Python wrapper drops those when assembling the response.
- `src/db/procedures.py`: new `get_lecturer_groups(lecturer_id)` wrapper.
- `src/models/admin.py`: `LecturerForAdmin` gains `GroupCount: int`. New `GroupMember` and `LecturerGroup` models. `LecturerGroup.Members` is a list of `GroupMember`.
- `src/api/v1/admin.py`:
  - `_row_to_lecturer` propagates `GroupCount`.
  - New `GET /Admin/Lecturers/{id}/Groups` endpoint. Walks the joined rows and groups them into `LecturerGroup` objects keyed by `ProjectId`, skipping rows with NULL member columns. Auth: Admin only.

**Frontend**
- `app/admin/users/page.tsx`:
  - `Lecturer` interface gains `GroupCount`. New `GroupMember` and `LecturerGroup` interfaces.
  - `lecturerStudents` state replaced with `lecturerGroups` (cache-busting on assignment changes still wired).
  - `toggleLecturer` now fetches `/Admin/Lecturers/{id}/Groups` instead of `/Students`.
  - Each lecturer row shows two badges: "N groups" and "N supervised students" (the previous single "N students" badge was renamed for clarity since the count meaning didn't change).
  - The expanded panel shows one bordered card per group: title + status + member count + GitHub repo link (when set), description, and a per-member list with name, "(Lead)" tag where applicable, index number, and email.
  - Page subtitle updated to mention the new drilldown.

**Verified end-to-end (curl + LocalDB)**
- `GET /Admin/Lecturers` returns `GroupCount` alongside `StudentCount` for every lecturer.
- `GET /Admin/Lecturers/5/Groups` returns 1 group containing the 1 lead member (the existing test project + student). Other lecturers (`UserId 8, 10`) with no projects return `[]` and show `0 groups · 0 supervised students` in the list.
- The mapping correctly drops NULL-member rows from projects with no members.

### 2026-05-08 — Claude (Opus 4.7) — IndexNumber on signup, login by email-or-index, self-service profile + password change
**What it is**
Three related changes, all wired end-to-end:
1. **Signup**: students now have a required Index Number field. Lecturers don't see it (only Students get index numbers).
2. **Login**: the username field now accepts **email OR index number**. Same password. The label and placeholder were updated to match.
3. **Profile editing**: clicking the user's name/avatar in the sidebar opens a new `/profile` page where any user (Student / Lecturer / Admin) can edit their full name, email, index number (Students only), and change their password. Self-edits cannot escalate role — only Admin can change UserRole.

**Backend**
- `sql/procedures.sql`:
  - `sp_UpdateUser` rewritten as a partial update. Every column-arg is `NULL` by default; only non-null values overwrite (COALESCE pattern). Two new args: `@PasswordHash` (only updated if non-null) and `@ClearIndex BIT` (force IndexNumber → NULL). Old callers still work since they passed all four columns.
  - New `sp_GetUserByEmailOrIndex @Identifier` — `SELECT TOP 1 ... WHERE Email = @Identifier OR IndexNumber = @Identifier`. Used by login.
- `src/db/procedures.py`: `update_user` rewritten with all-optional kwargs + `password_hash` + `clear_index`. New `get_user_by_email_or_index` wrapper.
- `src/models/user.py`: `UserUpdate` rewritten — every field optional, plus new `Password: Optional[str]`. Comments document the contract (`""` to clear index, `Password` is hashed server-side).
- `src/api/v1/user_auth.py`:
  - `POST /UserAuth/Login` now uses `db.get_user_by_email_or_index(form.username)` and returns 401 "Invalid credentials" (instead of "Invalid email or password") since the identifier could be either.
  - `POST /UserAuth/Register` now also rejects HTTP 400 "Index number already in use" if the supplied IndexNumber clashes with another user.
  - `PUT /UserAuth/{user_id}` rewritten to be a partial update — only updates fields the caller actually provides. Hashes Password if present. Self-edits silently ignore `UserRole` changes (only Admin can move a user between roles). Same uniqueness check on IndexNumber.
- **Schema**: no DDL change. Tried a filtered `UNIQUE INDEX` on `IndexNumber WHERE IndexNumber IS NOT NULL`, but the aioodbc connection pool doesn't set `QUOTED_IDENTIFIER ON` per-session, which made every subsequent `INSERT` into Users fail. Reverted to the dropped state and enforce uniqueness at the API layer instead. The reverted index is documented as "do not re-add" in `add_github_url.sql`.

**Frontend**
- `app/signup/page.tsx`: new `indexNumber` state, validation (required when role is `student`), and the field is conditionally rendered between Email and Password — only shown when the Student role is selected. Posts `IndexNumber` as part of the `/UserAuth/Register` body (sends `null` for lecturers).
- `app/login/page.tsx`: the email input is now a plain text input labeled "Email or Index Number" with placeholder "Email or index number". Backend handles either. (Demo-credentials block left untouched.)
- `app/profile/page.tsx` (new): two stacked cards.
  - **Profile details** card: name + email + (Students only) index number + Save button → `PUT /UserAuth/{userId}` with the changed fields. Helper line on the index input explains "you can sign in with either".
  - **Change password** card: current password + new password + confirm. Verifies the current password by attempting a fresh login first (no dedicated verify endpoint), then PUTs `{Password}` if it matched. Validates length ≥ 6 and confirm matches client-side.
- `components/layout/sidebar.tsx`: the user info area at the bottom of the sidebar is now a `<Link href="/profile">` (instead of a plain div) with a hover effect, so clicking the user's name or avatar from any page opens the profile editor. Available to all roles (Student / Lecturer / Admin).

**Verified end-to-end (curl + LocalDB)**
- Register `IDX1778253493` student with that index → success.
- Login with email → 200. Login with `IDX1778253493` (the index number) → 200. Same JWT shape.
- Bad password → 401 "Invalid credentials".
- `PUT /UserAuth/{id} {FullName: "Renamed Stud"}` → email/role/index preserved.
- `PUT {IndexNumber: "NEWIDX..."}` → updated; subsequent login with the new index works.
- `PUT {Password: "newpass99"}` → old password fails 401; new password works.
- `PUT {UserRole: "Admin"}` from self → silently ignored, role still "Student" on profile re-fetch.
- Register a 2nd user with a duplicate IndexNumber → HTTP 400 "Index number already in use".
- Email duplicate still 400 "Email already registered".
- `PUT {IndexNumber: ""}` clears the field to NULL.

### 2026-05-08 — Claude (Opus 4.7) — Dashboard task-status counts + per-project total score (project + files)
**What it is**
Two dashboard additions:
1. **Task status breakdown** — three coloured count tiles in the "Tasks Assigned to Me" card showing how many tasks are in **To Do** (blue), **In Progress** (yellow), and **Completed** (emerald). Replaces the single "X total" badge.
2. **Per-project total score** — each project card on the dashboard now shows the project's total mark out of 100, computed as `LecturerScore + Σ(submission.Score)`. The breakdown is shown directly underneath: `= 50 (project / GitHub) + 37 (3 files)`. Different projects have different totals (the user's clarified rule: each project is its own 100; no cross-project aggregation, no GPA).

The lecturer's "view student" Dashboard tab gets the same task-status tiles, and the Projects tab + Grades tab use the same total formula. Mirrors are read-only on the lecturer side.

**Backend**
- `sql/procedures.sql` — three SPs extended to compute and return two extra columns each:
  - `sp_GetMyProjects` (student's `/Projects/Mine`)
  - `sp_GetSupervisedProjects` (lecturer's `/Projects/Supervised`)
  - `sp_GetStudentDetailForLecturer` Result Set 2 (Projects)
  - The new columns: `SubmissionScoreSum INT` (sum of all `Submissions.Score IS NOT NULL` for that project, 0 if none), `ScoredSubmissionCount INT` (how many submissions have been scored — used as the "is anything scored?" signal so a 0-mark file isn't ignored).
  - Implemented as correlated subqueries inside the existing `SELECT` (no GROUP BY churn).
- `src/models/project.py` — `ProjectDetailedOut` adds `SubmissionScoreSum: int = 0` and `ScoredSubmissionCount: int = 0`.
- `src/api/v1/projects.py` and `src/api/v1/lecturer.py` — `_row_to_project_detailed` and the lecturer's StudentDetail mapper propagate the two new fields.

**Frontend**
- `app/dashboard/page.tsx` (student):
  - `Project` interface gains `SubmissionScoreSum` + `ScoredSubmissionCount`.
  - Tasks card header: removed "X total" badge. New `taskCounts = {Pending, InProgress, Done}` derived from `tasks`. Three coloured count tiles render below the title (blue/yellow/emerald), matching the task page's column colours.
  - Per-project banner rewritten as an IIFE that computes `total = projectMark + filesMark` and a `hasAnyMark` signal. Shows "Total: X/100" badge on the status row + the lecturer's-mark amber banner with "Total X/100" headline + a smaller breakdown line `= 50 (project / GitHub) + 37 (N files)`.
- `app/projects/page.tsx` (student): same total-score badge on the status row + same breakdown banner. The old standalone `Score: X/100` chip replaced with `Total: X/100`.
- `app/grades/page.tsx` (student): the big amber number on each project card is now the **total**, with a one-line subtitle showing the project + files breakdown. Same fields added to the local `Project` interface.
- `app/lecturer/students/[studentId]/page.tsx`:
  - `Project` interface gains the new fields.
  - DashboardTab: same 3-tile task-status breakdown as the student dashboard.
  - ProjectsTab: status row "Score: X/100" badge replaced with "Total: X/100".
  - GradesTab: per-project amber number is now the total, with the same breakdown subtitle.

**Math (verbatim from the user's clarification)**
- The whole project is 100% — the lecturer allocates points across the project mark (covers GitHub work) and per-file marks.
- Per-project total = project mark + sum of per-file marks. Different projects have different totals; **no aggregate / GPA / overall-grade is calculated.**

**Verified end-to-end**
- `EXEC sp_GetMyProjects @UserId=6` returns the new columns.
- `GET /Projects/Mine` for a student with `LecturerScore=75` and one scored file (`Score=18`) returns `LecturerScore: 75, SubmissionScoreSum: 18, ScoredSubmissionCount: 1` — total displays as 93/100 with the breakdown `= 75 (project / GitHub) + 18 (1 file)`.
- The frontend's `hasAnyMark` correctly distinguishes "not yet scored" (no project mark AND no scored files) from "0 — scored 0".

### 2026-05-08 — Claude (Opus 4.7) — Real Grades page: per-project + per-file marks, no aggregate
**What it is**
Replaced the hard-coded mock `app/grades/page.tsx` (GPA charts, fake per-semester data) with a real listing fed from the existing endpoints. The student-side rule (per the user's clarification): **track per-project and per-file scores only — do not compute a GPA, total, or any aggregate.** The lecturer's "view student" Grades tab mirrors this view.

**Frontend (no backend changes — reuses the score fields landed earlier today)**
- `app/grades/page.tsx`:
  - Fetches `/Projects/Mine`, then `/Submissions?ProjectId=…` per project in parallel.
  - For each project: a card with the lecturer's project score (large amber number, "Not yet scored" badge if null), the lecturer's review (amber-tinted band), and a list of submissions — each with its own per-file score badge and the lecturer's per-file feedback if any.
  - One-line subtitle: "Marks awarded by your lecturer, listed per project and per file. No overall grade is calculated." Removed all the recharts/StatCard imports.
  - Exports a reusable `ProjectGradesCard` so the lecturer's tab and the student page share the visual shape (the lecturer's tab has a slightly different copy, so it inlines the card body rather than importing).
- `app/lecturer/students/[studentId]/page.tsx` — `GradesTab` rewritten:
  - Accepts `projects` and `submissions` from the parent (already fetched once on mount via `/Lecturer/Students/{id}`).
  - Groups submissions by project and renders the same per-project + per-file structure.
  - Editor banner at the top reminds the lecturer: scores are read-only here; to change a score they should use the Projects tab (project mark) or Files tab (per-file mark).
  - Removed the placeholder "not yet wired" copy.

**Removed**
- Section 9 entry "fully hard-coded fake data; no backend calls" for the grades page.
- Mocked GPA / per-semester chart code (`recharts` imports were unused outside this page; left in package.json since other code might still pull it in).

**Verified**
- Backend: no API surface changed; the same endpoints already return the LecturerScore/LecturerReview/Score fields used here (verified end-to-end in the previous changelog entry). The Grades page just reads them.
- Frontend: not browser-tested. The new page only uses primitives that were already in use (`GlassCard`, `Badge`, `Spinner`, `Award`/`FileText` icons), so no missing imports.

### 2026-05-08 — Claude (Opus 4.7) — Lecturer awards marks: per-project score + general review, per-file score
**What it is**
Lecturers can now mark a student's work and write a general review. Two scoring surfaces:
- **Project-level**: a 0–100 score + a free-text general review on the whole project (covers GitHub work, overall direction, etc.). Set on the lecturer's "view student" → Projects tab. Shown to the student (read-only) on their dashboard and projects list.
- **Per-file**: a 0–100 score per submission, alongside the existing per-file feedback textarea. Set on the lecturer's "view student" → Files tab. Shown to the student (read-only) on their files page.

The lecturer's Files tab now also has separate **Read online** (eye icon, opens in new tab — PDFs render inline via the browser's native viewer) and **Download** (download icon, forces a save to disk) buttons next to each file, instead of one ambiguous icon.

**Schema**
- `Projects.LecturerScore INT NULL`, `Projects.LecturerReview NVARCHAR(MAX) NULL`, `Projects.ScoredAt DATETIME2 NULL`
- `Submissions.Score INT NULL`
- All idempotent via `add_github_url.sql`; `schema.sql` updated for fresh installs.

**Backend**
- `sql/procedures.sql`:
  - New `sp_UpdateProjectScore @ProjectId, @LecturerScore, @LecturerReview, @ClearScore, @ClearReview` — partial update with explicit clear flags. Stamps `ScoredAt = SYSUTCDATETIME()` on every call.
  - `sp_UpdateSubmissionFeedback` extended to also accept `@Score` (and `@ClearFeedback`/`@ClearScore` flags). Existing single-arg callers still work.
  - All project-reading SPs (`sp_GetProjectById`, `sp_GetMyProjects`, `sp_GetSupervisedProjects`, `sp_GetStudentDetailForLecturer`'s Projects result set, `sp_UpdateProjectGithub`, `sp_UpdateProjectDetails`, `sp_UpdateProjectScore`) now return `LecturerScore, LecturerReview, ScoredAt`.
  - All submission-reading SPs (`sp_GetSubmissions`, `sp_GetSubmissionById`, `sp_UpdateSubmission`, `sp_UpdateSubmissionFeedback`, `sp_GetStudentDetailForLecturer`'s Submissions result set) now return `Score`.
  - `sp_GetMyProjects` and the StudentDetail Projects result set were also wrapped in subqueries to avoid the `SELECT DISTINCT + ORDER BY` issue (same trick used earlier for tasks).
- `src/db/procedures.py` — new `update_project_score` wrapper; `update_submission_feedback` extended with `score` + `clear_*` params.
- `src/models/project.py` — `ProjectOut` exposes `LecturerScore/LecturerReview/ScoredAt`. New `ProjectScoreUpdate` request model with `LecturerScore: Optional[int] = Field(None, ge=-1, le=100)`.
- `src/models/submission.py` — `SubmissionOut` exposes `Score`.
- `src/api/v1/submissions.py` — local `FeedbackUpdate` extended with optional `Score`. The endpoint validates 0–100 (or `-1` to clear) and translates to the wrapper's clear flags. `_row_to_sub` propagates the new field.
- `src/api/v1/projects.py` — `_row_to_project` and `_row_to_project_detailed` propagate the new fields. New `PATCH /Projects/{id}/Score` endpoint. Auth: only the project's supervising lecturer (`current.role == "Lecturer" AND project.supervisorid == current.user_id`) or Admin. Validates score is 0–100 or `-1` to clear.
- `src/api/v1/lecturer.py` — `get_student_detail` now passes through the new project + submission fields.

**Frontend**
- `app/lecturer/students/[studentId]/page.tsx`:
  - New parent state for score drafts (per-submission `scoreDrafts`, per-project `projectScoreDrafts` + `projectReviewDrafts`).
  - `saveFeedback(submissionId)` rewritten to send both `LecturerFeedback` and `Score` (validates 0–100 client-side; empty input becomes `-1` = clear).
  - New `saveProjectScore(projectId)` → `PATCH /Projects/{id}/Score`.
  - **Files tab**: per-submission row gets a 2-column "Score (0–100)" + "Feedback" grid above the Save button. The download icon split into "Read online" (Eye → opens in new tab; PDFs render inline) and "Download" (download attribute → forces save).
  - **Projects tab**: each project card gets a "Mark this project" section with a Score input + a multi-line "General review" textarea + a Save button. Existing "Lecturer score: X/100" badge appears next to the status badge when scored.
- `app/dashboard/page.tsx` (student): each project card now has an amber-bordered banner showing "Lecturer's mark: X/100" + the review text + the date, when scored. `Project` interface extended with the new fields.
- `app/projects/page.tsx` (student): same banner on each project card; also a "Score: X/100" badge on the status row.
- `app/files/page.tsx` (student): the existing emerald feedback band now also shows the per-file score in the badge ("Lecturer feedback · 18/100"), and renders even if only the score is set (no feedback yet).

**Verified end-to-end (curl + LocalDB)**
- Lecturer `PATCH /Projects/{id}/Score {LecturerScore:87, LecturerReview:"..."}` → row returns score, review, and `ScoredAt`. Student `GET /Projects/Mine` reflects the score+review.
- Partial update with `{LecturerScore:92}` only → review preserved.
- Clear with `{LecturerScore:-1}` → score becomes null, review preserved.
- Clear with `{LecturerReview:""}` → review becomes null, score preserved.
- `PATCH /Submissions/{id}/Feedback {LecturerFeedback:"...", Score:18}` → returns `Score:18, LecturerFeedback:"..."`.
- Pydantic rejects `{LecturerScore:101}` with HTTP 422.
- Outsider lecturer (not the supervisor) → HTTP 403 `"Only the supervising lecturer can score this project"`.
- Student trying `PATCH /Projects/{id}/Score` → HTTP 403 (not a supervisor).
- `GET /Lecturer/Students/{id}` returns Project rows with LecturerScore/LecturerReview/ScoredAt and Submission rows with Score.

### 2026-05-08 — Claude (Opus 4.7) — Drag-to-reorder tasks within a column (kanban with positions)
**What it is**
Iteration on the kanban drag-drop. The student can now also rearrange tasks **within** the same column — drop a card on top of another card and it inserts above (or below, depending on which half of the card the cursor is on). Drop in column padding to append. The new order persists across reloads, and the lecturer's "view student" Tasks tab shows the same order.

**Schema**
- New `Tasks.SortOrder INT NULL`. Idempotent migration in `add_github_url.sql`; `schema.sql` updated for fresh installs. NULL means "not yet positioned" — those rows fall to the bottom of their column.

**Backend**
- `sql/procedures.sql`:
  - `sp_GetTasksForUser` now `ORDER BY TaskStatus, COALESCE(SortOrder, 2147483647), CreatedAt DESC`. Same for `sp_GetTasksByProject`. Wrapped the user SP body in a subquery to satisfy `SELECT DISTINCT` + non-trivial ORDER BY.
  - `sp_UpdateTaskStatus` accepts new `@SortOrder INT = NULL`. NULL = leave unchanged, `-1` = clear back to NULL, otherwise set.
  - `sp_GetTaskById` extended to return `SortOrder`.
- `src/db/procedures.py` — `update_task_status` takes `sort_order: Optional[int]` and forwards it.
- `src/models/task.py` — `TaskUpdate` adds optional `SortOrder`; `TaskOut` exposes it.
- `src/api/v1/tasks.py` — `_row_to_task` propagates `SortOrder`; `PUT /Tasks/{id}` forwards `payload.SortOrder` to the wrapper.
- `src/api/v1/lecturer.py` — fix: `list_student_tasks` was building `TaskOut` objects without forwarding `SortOrder`, so the lecturer always saw `null`. Now passes it through.

**Frontend (`app/tasks/page.tsx`)**
- New `Task.SortOrder: number | null` field; `sortColumn(tasks)` mirrors the SQL ORDER BY so optimistic local order matches the next refetch.
- `applyDrop(draggedId, targetColumn, targetTaskId, insertBefore)`:
  - Builds the new ordering for the target column (insert at index based on `targetTaskId` + `before` flag, or append if dropping in column space).
  - If the source column differs, also renumbers it (so positions stay 0..N-1 dense).
  - Computes which tasks actually changed (status OR SortOrder), then issues those PUTs in parallel via `Promise.all` with `{TaskStatus, SortOrder}` payloads.
  - On any failure, rolls back local state.
- Drop targets are now BOTH the column AND each card. Cards capture `onDragOver` (stop propagation), measure cursor Y vs card midpoint to choose "before" vs "after", and render an indigo bar above/below to preview the insertion point.
- Empty columns show "Drop tasks here" with the indigo highlight when hovered.

**Verified end-to-end (curl + LocalDB)**
- Lecturer assigns 3 tasks → student sees them in default (CreatedAt-DESC) order, all `SortOrder = null`.
- Student PUTs reorder: target Pending column = [A, C, B] with SortOrder 0/1/2. Re-fetched `/Tasks/Mine` returns exactly that order with the assigned SortOrder values.
- Student moves B to InProgress with SortOrder=0, renumbers Pending → A=0, C=1. Re-fetch shows the cross-column move + per-column ordering correctly.
- Lecturer fetches `/Lecturer/Students/{id}/Tasks` → same ordering, with SortOrder values now exposed (was the lecturer.py mapping bug, fixed in this same change).
- Auth still 403s outsiders on `PUT /Tasks/{id}` (verified previously).

### 2026-05-08 — Claude (Opus 4.7) — Lecturer "view student" gets a tab bar (Dashboard / Projects / Tasks / Files / Grades; no Messages)
**What it is**
Iteration on the previous entry. The lecturer's per-student page now opens with a sticky tab bar so the lecturer can navigate the student's app the way the student does — but with **no Messages tab** (intentional: the lecturer must not see the student's chats). Tabs:
- **Dashboard** — stat cards + tasks-assigned + upcoming meetings + project mini-cards (members + GitHub link). Mirrors `app/dashboard/page.tsx`.
- **Projects** — flat project list with description, status, member roster, and GitHub link. Mirrors `app/projects/page.tsx` (no Edit button — read-only).
- **Tasks** — three-column board (To Do / In Progress / Completed). Mirrors `app/tasks/page.tsx`'s kanban shape (read-only — no drag/status edits).
- **Files** — submissions list. The Feedback editor lives here (this is the lecturer's own data, not the student's, so it stays writeable).
- **Grades** — placeholder banner explaining the feature isn't wired to backend yet (matches the student's own `app/grades/page.tsx` which is hard-coded mock).

**Frontend** (single-file change)
- `app/lecturer/students/[studentId]/page.tsx` — restructured into a tabbed page:
  - New `TabKey` union and `TABS` array (label + lucide icon per tab).
  - Sticky tab bar (`sticky top-0 z-10 backdrop-blur bg-background/80`) so it stays visible while the user scrolls long lists.
  - Pulled each tab body into a small subcomponent (`DashboardTab`, `ProjectsTab`, `TasksTab`, `FilesTab`, `GradesTab`) so the main component reads as a router. All five share the same parent state — data is fetched once on mount, the active tab just chooses which slice to render.
  - Header card now says "Viewing as {firstName} — read-only" so the lecturer always sees the framing while bouncing across tabs.
  - The "Message" button stays on the header (it opens a DM thread, not a view of the student's other messages).

**No backend work** — all the data this page needs already comes from endpoints added in the previous entries (`/Lecturer/Students/{id}`, `/Lecturer/Students/{id}/Tasks`, `/Lecturer/Students/{id}/Meetings`, `/Projects/{id}/Members`).

**Verified**
- Backend smoke tests from the previous entries are still valid (no API changes).
- File compiles via `Write` (full replacement). Browser-level smoke test still required.

### 2026-05-08 — Claude (Opus 4.7) — Lecturer "view student" page mirrors student dashboard (read-only)
**What it is**
When a lecturer opens a student's profile (`/lecturer/students/[id]`), they now see the same layout the student sees on their own dashboard — stat cards, tasks assigned to the student, the student's upcoming meetings, each project with members + GitHub link, and submitted files. **Strictly read-only on student-owned data**: no GitHub URL editor, no task status edits, no project edits. The lecturer keeps their own "Save Feedback" editor on each submission (that's lecturer-authored data, not student data) and the "Message" button (DM thread is a separate feature). **Messages content is never shown** on this page.

**Backend**
- `src/api/v1/lecturer.py` — added two new endpoints (Lecturer or Admin role):
  - `GET /Lecturer/Students/{student_id}/Tasks` → `list[TaskOut]`. Reuses existing `sp_GetTasksForUser` with the student's UserId.
  - `GET /Lecturer/Students/{student_id}/Meetings` → `list[MeetingOut]`. Reuses existing `sp_GetMeetingsForUser` with role `'Student'`.
  - Both go through new helper `_ensure_supervises(lecturer, student_id)` which 404s if the user isn't a Student, and 403s if the calling lecturer doesn't supervise them. Admin bypasses the supervisor check.
- `src/api/v1/projects.py` — loosened auth on `GET /Projects/{id}/Members`. Previously: members + Admin only. Now also allows the project's supervising lecturer (`current.role == "Lecturer" AND project.supervisorid == current.user_id`). Needed so the lecturer's "view as student" page can show the project member list.

**Frontend**
- `app/lecturer/students/[studentId]/page.tsx` — restructured layout to mirror `app/dashboard/page.tsx`:
  - Header card retained, with new "Read-only view of student profile" badge.
  - 4 stat cards (Their Projects / Active / Awaiting Approval / Completed) — same shape as the student dashboard's stat row.
  - Two side-by-side cards: "Tasks Assigned to {firstname}" and "Their Upcoming Meetings", populated from the new endpoints. Same sorting (future-first) and "Past" badge as the student dashboard.
  - "Their Projects" section: each project shows Group (lecturer + members) and GitHub Repository, both **display-only** (no Save button, no `<Input>` editor). When no GitHub URL is set the panel says "No GitHub URL set" instead of an empty form.
  - Submitted Files section preserved with the existing per-submission Feedback editor (lecturer's own data; the student sees this feedback on their files page).

**Why feedback editing stays**
The user said the lecturer "cannot Update any information there for now". `LecturerFeedback` is the lecturer's own field — not student data — and the existing flow (added 2026-05-05) is the only way to leave feedback. Removing it would silently kill that feature. Keeping the editor matches the spirit of "read-only on student data".

**Verified end-to-end (curl against `uvicorn` on :8001)**
- Lecturer assigns task to assigned student → `GET /Lecturer/Students/{id}/Tasks` returns it.
- Lecturer schedules 1-on-1 + cohort meeting → `GET /Lecturer/Students/{id}/Meetings` returns both with correct `LecturerName`/`StudentId`.
- Supervising lecturer can `GET /Projects/{id}/Members`; non-supervisor lecturer gets HTTP 403 "Not a member of this project".
- Outsider lecturer trying `GET /Lecturer/Students/{id}/Tasks` (or `/Meetings`) gets HTTP 403 `"Student is not assigned to you"`.
- `python -c "from src.api.v1.lecturer import router; ..."` clean import; openapi shows the new routes.

### 2026-05-08 — Claude (Opus 4.7) — Edit existing project (title/description/GitHub) + add files
**What it is**
Project cards on the Projects page now have an "Edit" button (students only). Clicking it reopens the same modal pre-populated with the current project, where the student can update the title, description, GitHub URL, and attach **additional files** (each with its own description). Supervisor cannot be changed in edit mode (intentional — that's an admin concern).

**Backend (new endpoint + SP — first additions in this feature stack that needed real backend work)**
- `sql/procedures.sql` — new `sp_UpdateProjectDetails @ProjectId, @ProjectTitle, @Description, @GithubUrl, @ClearGithub`. Uses COALESCE so any field can be omitted. `@ClearGithub=1` forces `GithubUrl = NULL` (since COALESCE-with-NULL preserves the existing value otherwise — needed so the user CAN clear the URL). Applied to running DB.
- `src/db/procedures.py` — new wrapper `update_project_details(...)`.
- `src/models/project.py` — new `ProjectDetailsUpdate` Pydantic model. All fields optional. Empty-string `GithubUrl` interpreted as "clear it".
- `src/api/v1/projects.py` — new `PATCH /Projects/{project_id}` endpoint. Auth: project member or Admin (same rule as the existing `/Github` endpoint). Returns updated `ProjectOut`.

**Frontend (`app/projects/page.tsx`)**
- Added `editingProjectId` state and three helpers (`openCreateModal`, `openEditModal`, `closeModal`). The existing "Propose New Project" modal now serves both modes:
  - Title + description + GitHub URL inputs work in both modes; pre-populated in edit mode.
  - Supervisor `<select>` is hidden in edit mode (changing supervisor is an Admin-only action via `/Admin/Students/{id}/Supervisor`).
  - File rows section heading switches to "Add More Files" with hint "New files added here. Manage existing files on the Files page."
  - Submit button label switches between "Submit Proposal" / "Save Changes" and the spinner text adapts.
- New per-card Edit button (amber pill, pencil icon) — visible only when `user.UserRole === 'Student'`.
- Submit logic: if editing, sends `PATCH /Projects/{id}` with title/description/githubUrl, then loops the new file rows (`POST /Submissions` per file). If creating, unchanged behavior.

**Verified end-to-end (curl against running backend, real LocalDB)**
- `PATCH /Projects/{id}` with only `ProjectTitle` → other fields preserved.
- with only `Description + GithubUrl` → title preserved, both updated.
- with all three → all updated.
- with `GithubUrl: ""` → DB row's `GithubUrl` becomes NULL; title/description preserved.
- Outsider student PATCH → HTTP 403 `"Not authorized to edit this project"`; owner re-fetch confirms title was not modified.
- Multipart `POST /Submissions` for two files (chapter 1 + 2) on the new project, then `PUT /Submissions/{id}` to (a) change description only and (b) replace file + change description. Both work; final list shows the new `FileUrl` `p2_u6_ch1_v2.txt` and updated `Comments` `"Chapter 1 - Final"`.
- Outsider student `PUT /Submissions/{id}` → HTTP 403 `"Only the owner can update this submission"`.

### 2026-05-08 — Claude (Opus 4.7) — Multi-file upload in Propose Project + edit existing files
**What it is**
When a student proposes a new project, the modal now lets them attach multiple files (one per chapter, etc.), each with its own description text box. After submission, the student can also edit any uploaded file's description and replace its file contents from the existing Files page.

**No backend changes needed.** Re-uses the existing `POST /Submissions` (multipart) and `PUT /Submissions/{id}` endpoints — `Submissions.Comments` is the per-file description, `file_upload` is the file. So this is a frontend-only change.

**Frontend**
- `app/projects/page.tsx` — Propose Project modal extended:
  - Added a "Project Files" section with a repeatable row: description `<input>` + file picker + per-row remove button. "+ Add another file" appends a row.
  - On submit: first POSTs `/Projects/Propose`, then loops over rows that have a file and POSTs each as a multipart `/Submissions` with the new `ProjectId`, `Comments` (the description), and `file_upload`. Toast reports how many files actually uploaded; warns on partial failure.
  - Modal widened to `max-w-xl` with `max-h-[90vh] overflow-y-auto` so the file list doesn't push the action buttons off-screen.
  - New state: `submitting` flag (prevents double-submit + disables Cancel during upload), `fileRows` array.
- `app/files/page.tsx` — added per-row Edit:
  - New pencil icon shown only to the file's owner (`user.UserId === file.StudentId`).
  - Clicking Edit expands an inline second row containing a description `<input>` (pre-filled with current `Comments`) and an optional "Replace file" picker.
  - Save fires `PUT /Submissions/{id}` (multipart) with `Comments` always sent and `file_upload` only sent if a new file was chosen — matches the backend's "any field optional" behaviour. List refreshes on success.

**Notes**
- Per "keep it simple" memory: no new dependencies, no rich uploader, plain `<input type="file">` and `FormData`. Files upload sequentially (not in parallel) to keep the failure semantics simple — easy to count successes vs. failures.
- The Edit button is hidden for non-owners (lecturers, other students). Lecturers still get the existing Feedback flow; the Delete button still appears for the owner and for Admins.

**Verified (manual review)**
- TypeScript: no new types; reuses existing `apiFetch` for JSON calls and raw `fetch` + `FormData` for multipart (same pattern already used by the existing single-file uploader on the Files page).
- Backend compatibility: `POST /Submissions` already accepts `ProjectId` (Form), `Comments` (Form, optional), `file_upload` (File, optional) — see `src/api/v1/submissions.py:37`. `PUT /Submissions/{id}` accepts the same fields plus tolerates missing values — see `src/api/v1/submissions.py:107`. No SP or schema changes required.
- Browser smoke test still required (Claude did not start the dev server).

### 2026-05-05 — Claude (Opus 4.7) — Make schema.sql safe to re-run (no more accidental data loss)
**Bug:** `sql/schema.sql` started with 11 `DROP TABLE` statements, then `CREATE TABLE`. Anyone re-running it (per the documented setup steps) wiped all data. This is what emptied the Users table earlier in the project.

**Audit of all SQL files:**
| File | Destructive? |
| --- | --- |
| `student-project-ms/sql/schema.sql` | **Was YES, now NO** |
| `student-project-ms/sql/procedures.sql` | No (`CREATE OR ALTER PROCEDURE` only) |
| `student-project-ms/sql/seed_admin.sql` | No (`IF NOT EXISTS … INSERT`) |
| `add_github_url.sql` | No (`IF COL_LENGTH IS NULL ALTER ADD` only) |

**Fix**
- Rewrote `sql/schema.sql` to be idempotent: every table is created via `IF OBJECT_ID('dbo.X','U') IS NULL BEGIN CREATE TABLE X (...) END`. Re-running it preserves all data. Triggers use `CREATE OR ALTER TRIGGER` (also safe to re-run).
- New `sql/reset_database.sql` containing the destructive DROPs, prefixed with a big warning. This is the only script that destroys data and you have to choose to run it.
- README and the Setup section above updated to call out which scripts are safe and how to wipe the DB if you really mean it.

**Verified**
- Pre-run: `Users` had 4 rows.
- Re-ran `schema.sql` against the populated DB.
- Post-run: `Users` still has the same 4 rows (System Admin + 3 others). No data lost.

### 2026-05-05 — Claude (Opus 4.7) — Fix `Cannot read properties of null` after spinner fix
**Bug:** After the previous spinner fix, navigating to `/projects` (or any other protected page) without a token in `localStorage` produced `TypeError: Cannot read properties of null (reading 'UserRole')` in `ProjectsPage`. Cause: stopping the spinner exposed the JSX which references `user.UserRole`, `user.FullName`, etc — but `user` is still `null` until the user logs in.

**Fix**
- `hooks/use-auth.ts` — when `localStorage.token` is missing, `useAuth` now `router.push('/login')` (it previously only redirected on profile-fetch failure). So any unauthenticated visit to a protected page kicks the user to login.
- 5 pages that crash on null user (`dashboard`, `lecturer/dashboard`, `projects`, `files`, `tasks`) now have `if (!user) return null` immediately after the spinner check. The other 5 pages already include `|| !user` in their spinner check, which has the same protective effect (spinner shows briefly while `useAuth` redirects).

### 2026-05-05 — Claude (Opus 4.7) — Fix 404 on tasks page
**Bug:** Console error `Not Found` from `apiFetch` inside `fetchTasks` on `/tasks`. The page was calling `/Tasks/Projects/{id}/Tasks` but the live route is `/Projects/{id}/Tasks` (the router has `tags=["Tasks"]` but no `prefix`, so the path doesn't include `/Tasks`).

**Fix**
- `app/tasks/page.tsx` — corrected the URL to `/Projects/${selectedProjectId}/Tasks`. Confirmed against `GET /openapi.json` that this matches a registered route.
- Swept the rest of the frontend for similar typos; only legitimate references remain (`/Messages/Project/{id}` is a real endpoint).

### 2026-05-05 — Claude (Opus 4.7) — Theme overhaul (better contrast, more natural)
**Reported:** Both dark and light mode had hard-to-read text. Light mode used pure-white background with mid-grey text; dark mode used near-black `oklch(0.08)` with `bg-card/30` glass cards that were almost invisible.

**`app/globals.css` rewritten**
- **Light mode:** background changed from neutral white to a faint cool off-white (`oklch(0.975 0.005 250)`); foreground darkened to `oklch(0.18 0.02 265)`; muted-foreground darkened from `0.55` → `0.42` for stronger secondary-text contrast; border given a slight tint so it's visible on the off-white bg.
- **Dark mode:** background lightened from near-black `oklch(0.08)` to slate-navy `oklch(0.17 0.012 265)`; cards now `oklch(0.22)` so they're visibly raised above the page; muted-foreground brightened from `0.65` → `0.74`; primary indigo brightened from `0.55` → `0.65` so it pops on the darker base.
- **`.glass` utility** changed from `bg-card/30` (transparent) to solid `bg-card` so cards are readable in both modes. Hover state uses subtle white tint in dark mode and a light muted tint in light mode.
- Added `::selection` style so highlighted text uses the indigo accent.

**Component sweep**
- `dark:text-gray-500` → `dark:text-gray-400` and `dark:text-gray-600` → `dark:text-gray-500` across 10 page/component files. This bumps every mid-grey label, helper text and icon by one shade against the new darker bg, so secondary text is readable without changing the visual hierarchy. Light-mode classes left alone (already readable on the new soft off-white bg).

**Why this works**
On dark mode, the previous `oklch(0.08)` page bg + `bg-card/30` cards meant cards almost dissolved into the page — and any `text-gray-500` (~`oklch(0.55)`) on top of that had ~3:1 contrast (below WCAG AA). New dark-mode contrast: `0.96` foreground on `0.17` bg ≈ 12:1, `0.74` muted-fg on `0.22` cards ≈ 5:1. On light mode, secondary text is now `oklch(0.42)` (was `0.55`) on `oklch(0.94)` muted backgrounds → ≈ 5.5:1.

### 2026-05-05 — Claude (Opus 4.7) — Show all meetings on dashboard + red-dot unread alerts
**Bug 1 (meetings missing):** the student dashboard filtered out meetings whose `ScheduledAt` was more than 1 hour in the past, so meetings scheduled earlier the same day didn't show. Fixed: dashboard now shows every meeting the student has, sorted with future meetings ascending then past meetings descending. Past meetings get a "Past" badge and reduced opacity.

**New: red-dot unread alerts**

*Schema*
- `Users.LastSeenMessagesAt`, `Users.LastSeenMeetingsAt`, `Users.LastSeenTasksAt` — nullable `DATETIME2`. NULL = never seen → everything counts as unread for a brand-new user. Idempotent migration in `add_github_url.sql`; `schema.sql` updated to match for fresh installs.

*Backend*
- `sp_GetUnreadCounts @UserId` — returns `(NewMessages, NewMeetings, NewTasks)`. Logic per category, scoped to what each role can see (e.g. lecturers don't get unread *meetings* they themselves scheduled). Caller's own messages are excluded so sending a message doesn't count as unread for the sender.
- `sp_MarkCategorySeen @UserId, @Category` — updates the matching `LastSeen*At` to `SYSUTCDATETIME()`. Throws 50501 on an unknown category.
- New endpoints under `src/api/v1/user_auth.py`: `GET /UserAuth/Me/Unread` returning `UnreadCounts`, and `POST /UserAuth/Me/MarkSeen/{category}` returning 204 (FastAPI `Literal` validator → 422 if not one of `messages|meetings|tasks`).
- Wrappers `get_unread_counts` / `mark_category_seen` in `src/db/procedures.py`.

*Frontend*
- New hook `hooks/use-unread.ts` — polls `/UserAuth/Me/Unread` every 30s, exposes `markSeen(category)` for optimistic local clears. Skipped automatically for the admin role.
- `components/layout/main-layout.tsx` — calls `useUnread` once and forwards counts to the sidebar so every authenticated page picks up the dots without per-page wiring.
- `components/layout/sidebar.tsx` — each nav item declares which unread categories light it up. Student sees a red dot on **Dashboard** (meetings or tasks unread), **Tasks** (tasks unread), and **Messages** (messages unread). Lecturer sees a dot on **Messages**. Dot is rendered as a red circle with a 2px ring on the icon.
- `app/dashboard/page.tsx` — on first load, snapshots `NewTasks`/`NewMeetings` into local state (`hadUnreadTasks`, `hadUnreadMeetings`), then immediately fires `POST /UserAuth/Me/MarkSeen/{tasks,meetings}` so the next visit shows zero. The snapshot drives a red dot + "New" badge in each card title for THIS load only — exactly the "first time viewing it = read" behaviour the user asked for.
- `app/messages/page.tsx` — fires `POST /UserAuth/Me/MarkSeen/messages` on mount (errors swallowed; this is best-effort UX).

**Verified**
- DB-level: `EXEC sp_GetUnreadCounts @UserId=2` → `(1,2,2)`. Then `EXEC sp_MarkCategorySeen @UserId=2,@Category='tasks'`. Then `EXEC sp_GetUnreadCounts @UserId=2` → `(1,2,0)`. Tasks zeroed; messages and meetings untouched.
- HTTP-level: `GET /UserAuth/Me/Unread` returns the JSON shape. `POST /UserAuth/Me/MarkSeen/garbage` → HTTP 422 with a clean validation error.

### 2026-05-05 — Claude (Opus 4.7) — Fix infinite spinner on every page
**Bug:** User reported the student section "keeps spinning" indefinitely. Root cause: every page had this pattern in its data-fetch effect —
```ts
if (!user) return
// try { ... } finally { setLoading(false) }
```
When `useAuth` resolves with `user=null` (e.g. JWT references a deleted user → toast + redirect to /login), the dashboard's effect fires, returns early, and never flips its local `loading` to `false`. The spinner check `if (authLoading || loading)` then hangs at `loading=true` forever, even though `authLoading` already became `false`. The router push to /login can race with this, but the page renders the spinner in the interim and (in some cases) the navigation is preempted.

**Fix:** Same change applied across **10 pages** (`dashboard`, `lecturer/dashboard`, `admin/dashboard`, `admin/users`, `lecturer/students`, `lecturer/students/[studentId]`, `messages`, `files`, `projects`, `tasks`):
```ts
if (!user) {
  if (!authLoading) setLoading(false)
  return
}
// ...
```
…and `authLoading` was added to each effect's dependency array so the effect re-runs when auth resolves. Net effect: the spinner now exits whenever auth has resolved, regardless of whether a user is set.

### 2026-05-05 — Claude (Opus 4.7) — Multi-student task assignment + Schedule Meeting
**Schema**
- `Tasks.ProjectId` made nullable (was NOT NULL). The FK is dropped + recreated as part of the same idempotent migration in `add_github_url.sql` so re-running it on the production DB is safe. `schema.sql` updated to match for fresh installs.
- New `Meetings(MeetingId, LecturerId, StudentId NULL, Title, Description, ScheduledAt, CreatedAt, UpdatedAt)` table. `StudentId NULL` ⇒ cohort meeting; non-null ⇒ 1-on-1.

**Backend**
- `sp_CreateTask` — `@ProjectId` now defaults to NULL.
- `sp_GetTasksForUser` — new SP returning every task visible to the caller (assigned to them, on a project they belong to, or on a project they supervise) joined to `ProjectTitle`.
- `sp_CreateMeeting`, `sp_GetMeetingsForUser` — new SPs. Validations: lecturer must be a Lecturer; 1-on-1 target must be a student assigned to that lecturer (50402). Read-side filters by role.
- Wrappers in `src/db/procedures.py`: `get_tasks_for_user`, `create_meeting`, `get_meetings_for_user`. `create_task` signature now accepts `Optional[int]` for project_id.
- New `src/models/meeting.py`. `src/models/task.py` — `TaskCreate.ProjectId` optional, new `TaskAssignToStudents`, `TaskOut.ProjectTitle`.
- New endpoints:
  - `POST /Tasks/Assign` — body `{StudentIds[], TaskTitle, TaskDescription}` — creates one task per student. Lecturer must supervise every listed StudentId (Admin override). Returns 403 with `Student {N} is not assigned to you` on mismatch.
  - `GET /Tasks/Mine` — caller's task list.
  - `POST /Meetings`, `GET /Meetings/Mine` — see endpoint table above.
- `src/api/v1/tasks.py` rewritten to wire new payloads + the existing single-task `POST /Tasks` (with optional ProjectId).
- New `src/api/v1/meetings.py` mounted at `/Meetings/*`. Registered in `src/main.py`.

**Frontend**
- `app/lecturer/students/page.tsx` — top-of-page "Assign Task" + "Schedule Meeting" buttons (cohort-level). Per-student card buttons launch the same modals pre-targeted to that student.
  - **Assign Task modal:** project picker REMOVED. Two-toggle target picker: "All my students (N)" or "Specific students" with a checkbox list. Title + description fields. Submits to `POST /Tasks/Assign`.
  - **Schedule Meeting modal:** target toggle "All my students" / "One student" (with dropdown), date `<input type="date">` + time `<input type="time">`, title, description. Submits to `POST /Meetings` with the date and time combined into an ISO string.
- `app/dashboard/page.tsx` — new "Tasks Assigned to Me" and "Upcoming Meetings" cards above the projects list. Tasks pulled from `/Tasks/Mine` (filtered to non-Done, top 5). Meetings from `/Meetings/Mine` (filtered to upcoming, top 5). Each meeting is badged "Cohort" or "1-on-1".

**Verified**
- Lecturer (id 5) `POST /Tasks/Assign {"StudentIds":[6],"TaskTitle":"Read chapter 3"}` → 201 with one task row, ProjectId null.
- Student (id 6) `GET /Tasks/Mine` → sees that task.
- `POST /Meetings` cohort + `POST /Meetings {StudentId:6}` → 201; student `GET /Meetings/Mine` returns both.
- Cross-supervisor block: lecturer 5 trying to assign a task to student 2 (supervised by lecturer 4) → HTTP 403 `"Student 2 is not assigned to you"`.

### 2026-05-05 — Claude (Opus 4.7) — Cohort group chat (lecturer + all assigned students)
**What it is**
A third message target type so a lecturer's whole cohort (the lecturer + every student where `Users.SupervisorId = the lecturer's UserId`) can chat in a single shared thread. Sits next to the existing project-group chat and 1-on-1 DMs.

**Schema**
- `Messages.SupervisorGroupId INT NULL FK → Users(UserId)`. Idempotent migration in `add_github_url.sql`. Schema.sql also updated.
- Existing `CK_Messages_Target` CHECK relaxed to `ProjectId IS NOT NULL OR RecipientId IS NOT NULL OR SupervisorGroupId IS NOT NULL`. The patch drops + re-creates the constraint in two batches (single-batch ALTER fails because the new column doesn't exist when the CHECK is parsed).

**Backend**
- `sp_SendMessage` now accepts `@SupervisorGroupId`. Inline auth: only the lecturer themselves or one of their assigned students can post. THROWs 50301 (target not a Lecturer) or 50302 (sender not in cohort).
- New `sp_GetSupervisorGroupMessages @LecturerId @CallerId` — returns history; THROWs 50311/50312 with the same auth rules.
- `sp_GetUserById` now joins to expose `SupervisorId` + `SupervisorName` on the profile (the frontend needs this so a student knows which cohort they belong to).
- All other Messages SPs (`sp_GetMessages`, `sp_GetMessageById`, `sp_UpdateMessage`, `sp_GetChatHistory`, `sp_GetDirectMessages`) extended to return `SupervisorGroupId`. `sp_GetDirectMessages` also filters out cohort messages so DM history stays clean.
- `src/db/procedures.py` — `send_message` takes `supervisor_group_id`; new `get_supervisor_group_messages` wrapper.
- `src/models/message.py` — `MessageCreate.SupervisorGroupId` (validator updated to require any of the three targets); `MessageOut.SupervisorGroupId`.
- `src/models/user.py` — `UserDetailedOut.SupervisorId` + `SupervisorName`.
- `src/api/v1/messages.py` — `POST /Messages` accepts the new target; SP THROWs translated to clean 400/403. New `GET /Messages/Supervisor/{lecturer_id}`.
- `src/api/v1/user_auth.py` — `/UserAuth/Profile` and `/UserAuth/{user_id}` now return SupervisorId/SupervisorName.

**Frontend**
- `app/messages/page.tsx` — added a top "Cohort Group" section in the sidebar above project chats. Lecturer sees their own cohort labeled "My Students (Cohort)". Student sees their supervisor's cohort labeled "{SupervisorName} & Cohort". Polling and send wired to `/Messages/Supervisor/{lecturer_id}` and `POST /Messages {SupervisorGroupId}`. Header shows "Lecturer Cohort" instead of "Group Chat" / "Direct Message" when the cohort is active. The cohort entry is hidden if the user has no role-appropriate cohort (e.g. an unassigned student).

**Verified**
- Lecturer (id 5) posts to `/Messages {SupervisorGroupId:5}` → 201.
- Assigned student (id 6, supervised by 5) posts → 201.
- Both fetch `/Messages/Supervisor/5` and see both messages.
- Admin (not in cohort) fetches `/Messages/Supervisor/5` → HTTP 403 with `"Not a member of this supervisor group"`.
- `/UserAuth/Profile` for the student returns `SupervisorId: 5, SupervisorName: "Dr Lect"`.

### 2026-05-05 — Claude (Opus 4.7) — Lecturer "My Students" + per-student detail + feedback
**Schema**
- `Submissions.LecturerFeedback NVARCHAR(MAX) NULL` and `Submissions.FeedbackAt DATETIME2 NULL`. Added to both `sql/schema.sql` and `add_github_url.sql` (idempotent). Applied to running DB.

**Backend**
- 3 new SPs in `sql/procedures.sql`:
  - `sp_UpdateSubmissionFeedback` — sets `LecturerFeedback` + stamps `FeedbackAt`.
  - `sp_GetMyStudents @LecturerId` — list of students where `Users.SupervisorId = @LecturerId`, plus `ProjectCount`, `SubmissionCount`, `LatestGithubUrl`.
  - `sp_GetStudentDetailForLecturer @LecturerId @StudentId` — multi-result-set procedure: validates the student is assigned to the lecturer (THROWs 50201 if not), then returns student basics + projects + submissions in three separate result sets. Existing `sp_GetSubmissions/sp_GetSubmissionById/sp_UpdateSubmission` updated to also return `LecturerFeedback` + `FeedbackAt`.
- `src/db/procedures.py` — added `_exec_multi` helper (handles `cursor.nextset()` to fetch every result set), plus wrappers `update_submission_feedback`, `get_my_students`, `get_student_detail_for_lecturer`.
- New router `src/api/v1/lecturer.py` mounted at `/Lecturer/*` (Lecturer or Admin role): `GET /Lecturer/Students`, `GET /Lecturer/Students/{id}`. The detail endpoint translates the SP's THROW 50201 into HTTP 403.
- New endpoint in `src/api/v1/submissions.py`: `PATCH /Submissions/{id}/Feedback`. Authorisation rule: caller must supervise either the project that owns the submission OR the student who made it (Admin overrides).
- New Pydantic models in `src/models/lecturer.py`. Existing `SubmissionOut` extended with `LecturerFeedback` + `FeedbackAt`.
- `src/main.py` registers the new router.

**Frontend**
- Replaced mock `app/lecturer/students/page.tsx` with real implementation. Lists students assigned to the current lecturer with stats (`ProjectCount`, `SubmissionCount`, `LatestGithubUrl`). Per row: **View Profile**, **Message** (deep-links to `/messages?to=studentId`), **Assign Task** (opens an inline modal that fetches the student's projects from `/Lecturer/Students/{id}` and POSTs to `/Tasks`), **Schedule** (placeholder toast — explicitly out of scope per "keep it simple").
- New `app/lecturer/students/[studentId]/page.tsx` — student detail page: header card with Message button, list of projects (with GitHub link), every submission with a per-row download/open + a feedback `<Textarea>` that PATCHes `/Submissions/{id}/Feedback`. Uses Next.js 16 `use(params)` for the route param.
- `app/messages/page.tsx` — reads `?to=userId` and `?project=projectId` query params on mount and selects the matching chat. If `?to` points to someone not in the contact map (rare edge), it falls back to a placeholder name; the API allows DM to any user.
- `app/files/page.tsx` — when a submission has `LecturerFeedback`, it's now shown beneath the file row in a green-tinted band so the student can see the feedback their lecturer left. Wrapped each row in a keyed `<Fragment>` to allow the optional second `<tr>`.

**Verified**
- Full chain via curl: register fresh lecturer + student → admin assigns → lecturer's `/Lecturer/Students` shows the student → `/Lecturer/Students/{id}` returns the detail payload → fetching a non-assigned student returns HTTP 403 with `"Student is not assigned to you"`.
- `python -c "import src.main"` clean.

### 2026-05-05 — Claude (Opus 4.7) — Mount Toaster + auth feedback on stale token
**Problem reported:** "Assign lecturer didn't work." Investigation showed two causes:
1. **`<Toaster />` from `sonner` was never mounted** in `app/layout.tsx`, so every `toast.success/error` call across the app was silent — assignments (and most other actions) succeeded or failed with zero visible feedback. From the user's view: "the button does nothing."
2. The Users table had been emptied at some point, so the JWT in the browser pointed to a deleted user. The profile fetch returned `"User not found"`, `useAuth` quietly logged the user out and redirected to `/login` with no explanation.

**Frontend**
- `app/layout.tsx` — added `import { Toaster } from 'sonner'` and mounted `<Toaster richColors closeButton position="top-right" />` inside the `ThemeProvider`. All existing `toast.*` calls now show.
- `hooks/use-auth.ts` — when the profile fetch fails, show a `toast.error("Your session is no longer valid…")` before redirecting, so a stale-token logout isn't silent.

**Database**
- Re-applied `sql/procedures.sql` + `add_github_url.sql` + `sql/seed_admin.sql` to the running DB so `admin@admin.com` / `1234567890` works again.

### 2026-05-05 — Claude (Opus 4.7) — Admin: assign students to lecturers + activity feed
**Schema**
- `Users.SupervisorId INT NULL FK → Users(UserId)` — a student's assigned lecturer. Added to both `sql/schema.sql` (fresh installs) and `add_github_url.sql` (idempotent patch). Applied to running DB.

**Backend**
- 7 new stored procedures in `sql/procedures.sql`: `sp_GetSystemStats`, `sp_GetStudentsForAdmin`, `sp_GetLecturersForAdmin`, `sp_GetLecturerStudents`, `sp_AssignSupervisor` (validates the target is actually a Lecturer; throws 50102 otherwise), `sp_GetActivityFeed` (project events + file uploads — no message content), `sp_GetMessageStats` (per-pair counts only — no message content).
- New Pydantic models in `src/models/admin.py`.
- New router `src/api/v1/admin.py` mounted at `/Admin/*` — all endpoints require role `Admin` via `require_roles("Admin")`.
- `src/main.py` includes the admin router.
- Wrappers added to `src/db/procedures.py`.

**Frontend**
- Rewrote `app/admin/dashboard/page.tsx` — dropped the fake stats / charts / system-status panel. Now: live stats from `/Admin/Stats`, banner when there are unassigned students, activity feed from `/Admin/Activities` with explicit "Message contents are private and not shown here" notice.
- Rewrote `app/admin/users/page.tsx` — two tabs (Students · Lecturers). Student tab has a per-row `<select>` that PATCHes `/Admin/Students/{id}/Supervisor` to (re)assign or unassign. Lecturer tab is expandable; clicking a lecturer fetches `/Admin/Lecturers/{id}/Students`.
- Removed Analytics + Settings from the admin sidebar in `components/layout/sidebar.tsx` (those pages remain mocked and were noise).

**Verified**
- `curl POST /UserAuth/Register` (Lecturer) → `PATCH /Admin/Students/1/Supervisor {LecturerId:4}` → student row returns with `SupervisorName: "Test Lecturer"`, lecturer row returns with `StudentCount: 1`.
- Validation: `PATCH … {LecturerId:3}` (where 3 is the Admin) returns HTTP 400 with `(50102) LecturerId does not refer to a Lecturer user`.
- Unassign with `{LecturerId:null}` returns the cleared row.

### 2026-05-05 — Claude (Opus 4.7) — Replace skeleton placeholders with circular spinner
**Frontend**
- New `components/custom/spinner.tsx` — reusable circular spinner using `Loader2` from `lucide-react` with `animate-spin`. Two variants: `page` (centered, fills 60vh) and `inline`. Optional `label`. Re-exported from `components/custom/index.ts`.
- New `app/loading.tsx` — Next.js App Router root loading UI; shows the page spinner while a route segment is loading or compiling (this is the main fix for the dark-flash between sidebar clicks in dev mode).
- Replaced gray-block `<Skeleton />` loading states with `<Spinner label="…" />` in: `app/dashboard/page.tsx`, `app/lecturer/dashboard/page.tsx`, `app/projects/page.tsx`, `app/messages/page.tsx`, `app/files/page.tsx`, `app/tasks/page.tsx`. Removed the now-unused `Skeleton` imports from each.

**Why:** User reported the page going blank/dark/purple between sidebar clicks. Two contributing causes: (1) no `app/loading.tsx`, so Next.js had no fallback during route compilation in dev; (2) initial-data-fetch was rendering large `Skeleton` rectangles whose `bg-muted` colour appears as the dark/purple flash. Both are now circular spinners.

### 2026-05-05 — Claude (Opus 4.7) — Auto-login on signup, working logout, default admin
**Backend**
- New `sql/seed_admin.sql` — idempotent seed for the default Admin user (`admin@admin.com` / `1234567890`). Hash generated via `src.core.security.hash_password`. Applied to the running DB; verified login returns HTTP 200 and a valid JWT.

**Frontend**
- `app/signup/page.tsx` — after `POST /UserAuth/Register`, immediately calls `login()` with the same credentials and routes to the role-appropriate dashboard. No more bouncing back to `/login`.
- `components/layout/main-layout.tsx` — provides a default `onLogout` (clears localStorage via `lib/api-client.ts::logout` and pushes `/login`). The sidebar's Logout button now works on every page without each page having to pass an `onLogout` prop. Existing pages can still override.

**Verified**
- `curl POST /UserAuth/Login` for `admin@admin.com` / `1234567890` → HTTP 200 with role `Admin`.

### 2026-05-05 — Claude (Opus 4.7) — Initial integration of frontend ↔ backend
**Backend**
- Added CORS middleware in `src/main.py`; new `CORS_ORIGINS` setting in `src/core/config.py` (defaults to `localhost:3000` and `127.0.0.1:3000`).
- Updated `sql/schema.sql` to include `Users.IndexNumber`, `Projects.GithubUrl`, and the nullable/extra `Submissions` columns so fresh installs match production.
- Replaced the corrupted `Backend codes/add_github_url.sql` with a clean idempotent patch that adds `GithubUrl`, `IndexNumber`, `SubmissionUrl`, `Comments`, and makes `Submissions.FileUrl` nullable.
- Added 5 stored procedures to `sql/procedures.sql`: `sp_GetMyProjects`, `sp_GetSupervisedProjects`, `sp_GetProjectMembers`, `sp_UpdateProjectGithub`, `sp_GetDirectMessages`.
- Added matching Python wrappers in `src/db/procedures.py`.
- New Pydantic models in `src/models/project.py`: `ProjectDetailedOut`, `ProjectMemberOut`, `GithubUrlUpdate`.
- New endpoints in `src/api/v1/projects.py`: `GET /Projects/Mine`, `GET /Projects/Supervised`, `GET /Projects/{id}/Members`, `PATCH /Projects/{id}/Github`.
- New endpoint in `src/api/v1/messages.py`: `GET /Messages/Direct/{user_id}`.

**Frontend**
- Rewrote `app/dashboard/page.tsx` (was broken — had a `// ... (rest of imports)` placeholder). Now: stats, group members, supervisor name per project, plus a simple GitHub URL textbox + clickable display per project. **No GitHub API stats** — kept intentionally simple per user direction.
- Rewrote `app/lecturer/dashboard/page.tsx` (had dead code after the component closed). Now uses `/Projects/Supervised`, lists members per group with their index number, shows GitHub link, supports approve/reject.
- Rewrote `app/messages/page.tsx`. DM is now functional via `/Messages/Direct/{user_id}`. Contacts list = members of the user's projects + lecturers. Polls every 3 seconds.
- Fixed `app/projects/page.tsx` — added missing `'use client'` directive (would have crashed). Switched to `Mine`/`Supervised` based on role.
- `app/files/page.tsx` and `app/tasks/page.tsx` — switched from `/Projects` to `Mine`/`Supervised`.

**Verified**
- Python files compile (`py_compile`).
- End-to-end `POST /UserAuth/Register` → `POST /UserAuth/Login` works and writes a bcrypt-hashed row to `dbo.Users`.

**Not yet done**
- Frontend was not started in a browser by Claude — manual UI smoke test still required.
- Pages listed in section 9 are still mocked or unwired.

### 2026-05-12 — Claude (Opus 4.7) — Client-facing summary report
**Docs**
- Added `Backend codes/System_Summary_Report.md` — a plain-language, client-deliverable overview of the system. Covers roles, end-to-end project life cycle, capability matrix, architecture diagram, security layers, data storage, deployment, deliberate scope exclusions, and operations. No code changes.

### 2026-05-12 — Claude (Opus 4.7) — .gitignore files for GitHub push
**Repo hygiene**
- Added `student-project-ms/.gitignore` (Python/FastAPI): excludes `__pycache__`, virtualenvs, `.env`, `uploads/`, `*.db`/`*.mdf`/`*.ldf`, test/coverage caches, type-checker caches, logs, and IDE/OS files.
- Updated `student-project/.gitignore` (Next.js): kept the existing v0 sandbox entries, added the standard Next.js set — `node_modules/`, `.next/`, `out/`, `build/`, `.env*`, `*.tsbuildinfo`, coverage, log files, common caches (`.turbo`, `.eslintcache`), IDE/OS files. `next-env.d.ts` is gitignored to match the Next.js default.
