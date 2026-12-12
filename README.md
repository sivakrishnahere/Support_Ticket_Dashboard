# Support Ticket Dashboard

A full-stack Support Ticket Dashboard built with **React (JavaScript + Vite)**, **Django REST Framework**, and **MySQL**. Designed to be clean, beginner-friendly, and easy to walk through in a 5-minute full-stack developer interview.

## Features

- **Session Authentication with CSRF Protection**: Login, registration, logout, and session check (`/api/auth/me/`) using Django sessions and a Vite same-origin `/api` proxy.
- **Role-Based Permissions**:
  - **Regular Users** can create tickets (starting as `Open` and unassigned, with `creator` set server-side from `request.user`), view their own tickets, see the assignee, and inspect their own ticket activity timeline.
  - **Support Staff** (`is_staff=True`) can view all tickets across users, claim unassigned tickets (`POST /api/tickets/<id>/claim/` without overwriting another staff member's claim), reassign or unassign tickets, and update status (`Open` → `In Progress` → `Resolved`).
  - All permissions are enforced in Django on both list and detail endpoints, preventing ID guessing (`404`), unauthorized status/assignment updates (`403`), and self-promotion to staff.
- **Activity Timeline**: Every status or assignee change is recorded in `TicketActivity` inside the same database transaction as the ticket update (skipping no-op updates) and shown on the ticket detail page.
- **Ticket Analytics (Recharts + Django Aggregation)**: Summary cards (`Open`, `In Progress`, `Resolved`, plus staff-only `Unassigned`), Status/Priority bar charts, an interactive **Open Tickets by Priority** bar chart (clicking a bar filters the table to Open + that priority), and a 30-day daily created line chart powered by `GET /api/tickets/analytics/`.
- **Combined Server-Side Filtering**: Filter tickets by `status`, `priority`, and (for staff) `assignment` (`me` / `unassigned`) via `GET /api/tickets/?status=...&priority=...&assignment=...` with loading, empty, and error states in React.

---

## Project Structure

```text
Support Ticket/
├── backend/
│   ├── config/              # Django project settings, PyMySQL shim, URLs
│   ├── tickets/
│   │   ├── management/commands/seed_demo.py
│   │   ├── migrations/
│   │   │   ├── 0001_initial.py
│   │   │   └── 0002_ticket_assignee_ticketactivity.py
│   │   ├── models.py        # Ticket and TicketActivity models
│   │   ├── permissions.py   # IsOwnerOrStaff, IsStaffUser, IsStaffForWrite
│   │   ├── serializers.py   # Ticket, detail, update, activity, user serializers
│   │   ├── tests.py         # API permission, assignment, timeline, and analytics tests
│   │   ├── urls.py
│   │   └── views.py         # Auth, staff, ticket, claim, activity, analytics views
│   ├── .env.example         # Placeholder environment variables
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── AuthForm.jsx
│   │   │   ├── TicketAnalytics.jsx
│   │   │   ├── TicketDetail.jsx
│   │   │   ├── TicketForm.jsx
│   │   │   └── TicketList.jsx
│   │   ├── api.js           # Fetch helper with CSRF token handling
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.js       # Proxies /api to http://127.0.0.1:8000
└── README.md
```

---

## Local Setup

### 1. Create the MySQL Database

Start MySQL locally and run:

```sql
CREATE DATABASE support_tickets CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'support_user'@'localhost' IDENTIFIED BY 'your-strong-password';
GRANT ALL PRIVILEGES ON support_tickets.* TO 'support_user'@'localhost';
FLUSH PRIVILEGES;
```

### 2. Configure Environment Variables

Copy `backend/.env.example` to `backend/.env` and replace the placeholder values (`DJANGO_SECRET_KEY`, `MYSQL_PASSWORD`):

```bash
cp backend/.env.example backend/.env
```

On Windows PowerShell:

```powershell
Copy-Item backend\.env.example backend\.env
```

### 3. Backend Setup (Django + DRF)

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

- **macOS / Linux**: `source .venv/bin/activate`
- **Windows PowerShell**: `.venv\Scripts\Activate.ps1` (or run `.venv\Scripts\python.exe` directly)

Install dependencies, apply migrations, and seed demo accounts + sample tickets:

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Django runs at `http://127.0.0.1:8000`.

> **Demo accounts created by `seed_demo`** (development only, when `DJANGO_DEBUG=True`):
> - Regular users: `alice` / `demo1234`, `bob` / `demo1234`
> - Support staff: `staff_sam` / `staff1234`, `staff_lee` / `staff1234`

### 4. Frontend Setup (React + Vite)

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

On Windows PowerShell if `npm.ps1` is blocked by execution policy, use `npm.cmd install` and `npm.cmd run dev`.

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`, keeping frontend and backend same-origin for session cookies and CSRF protection.

---

## Test Commands

Run the Django API test suite against MySQL (requires `MYSQL_USER` to have `CREATE DATABASE` permission for Django's test database):

```bash
cd backend
python manage.py test
```

If you want to run the API test suite quickly without a local MySQL server running, set `USE_SQLITE_FOR_TESTS=1`:

```bash
# macOS / Linux
USE_SQLITE_FOR_TESTS=1 python manage.py test

# Windows PowerShell
$env:USE_SQLITE_FOR_TESTS='1'; .venv\Scripts\python.exe manage.py test
```

Build the frontend for production check:

```bash
cd frontend
npm run build
```

---

## API Routes

| Method | Endpoint | Auth Required | Role | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/auth/csrf/` | No | Any | Sets the `csrftoken` cookie |
| `POST` | `/api/auth/login/` | No | Any | Authenticates user and starts session |
| `POST` | `/api/auth/register/` | No | Any | Registers a regular (`is_staff=False`) user |
| `POST` | `/api/auth/logout/` | Yes | Any | Logs out and clears session |
| `GET` | `/api/auth/me/` | Yes | Any | Returns `{ id, username, is_staff }` |
| `GET` | `/api/staff/` | Yes | Staff only | Lists active support staff eligible for assignment |
| `GET` | `/api/tickets/` | Yes | User / Staff | Lists own tickets (user) or all tickets (staff); supports `?status=`, `?priority=`, and staff `?assignment=me\|unassigned` |
| `GET` | `/api/tickets/analytics/` | Yes | User / Staff | Returns aggregated `summary` (`unassigned` staff-only), `by_status`, `by_priority`, `open_by_priority`, and 30-day `daily_created` counts |
| `POST` | `/api/tickets/` | Yes | User / Staff | Creates a ticket (`status` forced to `Open`, `assignee` null, `creator` forced to `request.user`) |
| `GET` | `/api/tickets/<id>/` | Yes | Owner / Staff | Returns ticket details and chronological `activities` (`404` if owned by another user) |
| `PATCH` | `/api/tickets/<id>/` | Yes | Staff only | Updates `status` and/or `assignee` and logs non-noop `TicketActivity` (`403` for regular users) |
| `POST` | `/api/tickets/<id>/claim/` | Yes | Staff only | Atomically claims an unassigned ticket (`409` if already claimed by another staff user) |
| `GET` | `/api/tickets/<id>/activity/` | Yes | Owner / Staff | Returns the ticket's activity timeline (`404` if owned by another user) |

---

## 5-Minute Interview Demo Walkthrough

1. **Alice creates a ticket (`alice` / `demo1234`)**:
   - Sign in as `alice`. Notice the analytics cards (`Open`, `In Progress`, `Resolved` — no staff `Unassigned` card) and ticket table show only Alice's tickets, with no status or assignment controls.
   - Create a new High-priority ticket. It starts as `Open` and `Unassigned`, and the analytics cards/charts update immediately.
2. **Support staff claims and resolves it (`staff_sam` / `staff1234`)**:
   - Log out and sign in as `staff_sam`. Notice the staff-only `Unassigned` card, the **Assigned to me / Unassigned** filter, and all customer tickets.
   - Click a bar in **Open Tickets by Priority** (`High`) to filter the table to Open + High tickets.
   - Click **Claim** on Alice's new ticket (`assignee` becomes `staff_sam`), then open the ticket detail page and change status to **Resolved** (or reassign to `staff_lee`). Both changes appear in the **Activity Timeline** and refresh the analytics cards and charts.
3. **Alice sees the timeline**:
   - Log out and sign back in as `alice`, open her ticket's detail page, and show the `Assignee: Unassigned → staff_sam` and `Status: Open → Resolved` entries by `staff_sam` with timestamps.
4. **Bob cannot see Alice's ticket or its activity (`bob` / `demo1234`)**:
   - Log out and sign in as `bob`. Only Bob's tickets and Bob's analytics counts are visible; requesting Alice's ticket URL (`/api/tickets/<id>/`) or activity URL (`/api/tickets/<id>/activity/`) returns `404 Not Found`.
