# Shomri Admin with a built-in feedback kit

A demo admin portal (Vue 3 + Vite + Tailwind) with a Gleap-style feedback
system served by FastAPI. The feedback system is built to be copied into
other projects:

- `frontend/src/feedback-kit/` — the widget and the team hub (Vue)
- `backend/feedback_kit/` — the API, storage and AI (FastAPI)

## Run it

Backend (Python 3.11+):

```
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env      # then add your OPENROUTER_API_KEY
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

Frontend (Node 20+), in a second terminal:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite forwards `/api` to the backend on port 8000.

## What's in it

**For people using the portal (the widget, bottom right)**
- Common questions: searchable answers ("What is Shomri?", common issues, account and billing), with "Did this help?" and a shortcut to message the team
- Report a problem: required description, optional screenshot you can circle, draw, box, highlight, label or black out; replay of the last minute, console and network logs, steps and device details attached automatically
- Print Screen or a pasted image asks "Took a screenshot? Report a bug"
- My reports: follow each bug's progress and read updates from the team
- Share feedback: optional rating, similar ideas shown while typing so people vote instead of posting twice, popular ideas to vote on
- Contact support: AI first reply plus "Your message has been received…", conversation history, image attachments, and a 1–5 rating when a chat is closed
- What's new: announcements with an unread dot

**For developers (Feedback hub → Bugs)**
- Board and list views, filters by priority and assignee, drag to change status
- Bug detail with screenshot, session replay, steps, console, network, environment and custom data (app version, role, plan)
- AI triage: summary, steps to reproduce, likely cause, suggested priority
- Possible duplicates (same failing request or similar wording) and "Mark duplicate"
- Copy as issue (Markdown for GitHub, Jira or Linear), team notes, activity log, updates to the reporter

**For support (Feedback hub → Support inbox, Ideas, Help content, Overview)**
- Inbox with filters (needs reply, mine, waiting, closed), assignment, waiting-time badges
- Saved replies with `{first_name}`, AI-drafted replies, internal notes
- Customer panel with the person's other bugs, ideas and conversations
- Ideas ranked by votes with public statuses (Under review, Planned, In progress, Shipped)
- Help content editor for common questions (with views and helpful %), announcements and saved replies
- Overview: open bugs by priority, failing requests, first response time, satisfaction, top ideas, most-read questions

## Pages and accounts

- `/` landing page, `/signup`, `/signin` — public. The help button is on every page.
- `/app/...` the portal — signed-in users only. The Feedback hub (`/app/feedback/...`) is for staff only.
- The first staff account (Kidus Mesfin, `kidus@shomri.example`) is created on first run; its password is written to `backend/.env` as `DEMO_STAFF_PASSWORD`. New sign-ups are members.
- Sign-in sets an httpOnly session cookie holding a signed token (JWT). The feedback API reads the reporter's identity from that token and ignores any identity sent in the request body.
- People who aren't signed in report as visitors (a random id kept in their browser, plus an optional unverified email). If they later sign in or sign up, their visitor reports move to their account.

## AI

Set `OPENROUTER_API_KEY` (and optionally `OPENROUTER_MODEL`) in `backend/.env`.
Without a key, the assistant answers from the common questions and triage uses
rules based on the captured logs, so everything still works.

## Before production

The API has no login yet, and the data lives in a local SQLite file
(`backend/.feedback-data/`). Add authentication and a real database before
real users touch it.
