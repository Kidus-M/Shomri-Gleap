"""Demo content so the widget and hub aren't empty on first run.

The common questions (FAQs) here are written for the Shomri demo portal.
Edit them in the hub under Help content, or change this file before the
first run of a new project.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .store import Store


def _ago(minutes: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def _ms_ago(minutes: float) -> int:
    return int((datetime.now(timezone.utc) - timedelta(minutes=minutes)).timestamp() * 1000)


FAQS = [
    # About the company
    ("About Shomri", "What is Shomri?",
     "Shomri is the operations portal our team uses to manage orders, customers, deliveries and reporting across all our warehouses. Everything you see in the sidebar (Dashboard, Users, Orders, Analytics) lives here."),
    ("About Shomri", "Who can I contact for help?",
     "Use Contact support in this panel. Our assistant answers right away, and a teammate follows up on anything it can't solve. Support hours are Monday to Friday, 8:00–18:00 East Africa Time."),
    ("About Shomri", "Where is my data stored and who can see it?",
     "Your data stays in Shomri's own systems. Only people in your organisation with the right role can see it: Viewers can read, Editors can change records, and Admins manage people and settings."),
    # Common issues
    ("Common issues", "Why won't my CSV export download?",
     "Exports can fail when a filter returns a very large result or the export service is busy. Try narrowing the date range or region and export again. If it still fails, use Report a problem so we get the error details automatically."),
    ("Common issues", "The page looks broken or won't load. What should I do?",
     "Refresh the page first (Ctrl+R). If it's still broken, clear your browser cache or try a private window. Still stuck? Report a problem and capture the page so we can see exactly what you see."),
    ("Common issues", "Why does inventory say it's out of sync?",
     "Inventory syncs with the warehouse system every 15 minutes. If a sync fails, the Orders page shows a warning. Wait a few minutes and press Sync inventory again. Repeated failures are worth reporting."),
    ("Common issues", "Dates or numbers show in the wrong format",
     "Go to Settings → Region and choose your language and time zone. Changes apply after you save and refresh the page."),
    # Account and access
    ("Account & access", "How do I reset my password?",
     "Sign out, then choose “Forgot password” on the sign-in page. A reset link arrives within a few minutes. Check your spam folder if you can't find it."),
    ("Account & access", "How do I invite a teammate?",
     "Admins can invite people from Users → Invite user. Enter their email, pick a role (Viewer, Editor or Admin) and send the invite."),
    ("Account & access", "Why can't I edit some records?",
     "Your role decides what you can change. Viewers can only read. Ask an Admin to change your role in Users if you need to edit."),
    # Billing
    ("Billing", "Where can I find invoices?",
     "Invoices are handled by our finance team. Send us a message from Contact support and they'll reply with the invoice you need."),
]

ANNOUNCEMENTS = [
    ("Report bugs with a screenshot", "Press Print Screen or use Report a problem to capture the page, circle what's wrong and send it. We get the technical details automatically.", "New", 60 * 24),
    ("Region filter on Orders", "You can now filter the Orders table by region. Thanks to everyone who voted for this idea!", "Improved", 60 * 24 * 6),
]

MACROS = [
    ("Greeting", "Hi {first_name}, thanks for reaching out. I'm looking into this now."),
    ("Need more details", "Hi {first_name}, could you tell me which page you were on and what you clicked just before this happened? A screenshot helps a lot too."),
    ("Bug logged", "Thanks {first_name}. I've logged this as a bug with our developers and will update you here as soon as it's fixed."),
    ("Fixed, please confirm", "Hi {first_name}, we've shipped a fix for this. Could you refresh the page and let me know if it works for you now?"),
    ("Closing", "Glad we could help, {first_name}! I'll close this conversation now. Message us any time."),
]


def _env(path: str) -> dict:
    return {
        "url": f"http://localhost:5173{path}", "pageTitle": "Shomri Admin",
        "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/142.0 Safari/537.36",
        "browser": "Chrome 142", "os": "Windows 10/11", "viewport": "1536 × 776", "screen": "1920 × 1080 @1.25x",
        "language": "en-US", "timezone": "Africa/Addis_Ababa", "referrer": "",
    }


def _bug(number: int, title: str, description: str, minutes: int, **extra) -> dict:
    created = _ago(minutes)
    bug = {
        "id": f"seed-bug-{number}", "number": number, "title": title, "description": description,
        "status": "open", "priority": "medium", "tags": [], "assignee": None,
        "reporter": {"id": "u-hana", "name": "Hana Bekele", "email": "hana@example.com", "kind": "user", "verified": True},
        "screenshot": None, "replay": None, "replayDurationMs": None,
        "environment": _env("/orders"), "customData": {"appVersion": "2.14.0", "role": "Editor"},
        "consoleLogs": [], "networkLogs": [], "breadcrumbs": [], "notes": [], "replies": [],
        "activity": [{"at": created, "text": "Reported from the widget"}],
        "duplicateOf": None, "triage": None, "reporterUnread": 0,
        "createdAt": created, "updatedAt": created,
    }
    bug.update(extra)
    return bug


def seed(store: Store) -> None:
    for i, (category, question, answer) in enumerate(FAQS):
        store.put("faqs", {
            "id": f"seed-faq-{i}", "category": category, "question": question, "answer": answer,
            "order": i, "helpful": 0, "notHelpful": 0, "views": 0,
            "createdAt": _ago(60 * 24 * 30 - i), "updatedAt": _ago(60 * 24 * 30),
        })
    for i, (title, body, tag, minutes) in enumerate(ANNOUNCEMENTS):
        store.put("announcements", {"id": f"seed-news-{i}", "title": title, "body": body, "tag": tag, "createdAt": _ago(minutes)})
    for i, (title, body) in enumerate(MACROS):
        store.put("macros", {"id": f"seed-macro-{i}", "title": title, "body": body, "createdAt": _ago(60 * 24 * 10 - i)})

    store.put("bugs", _bug(
        101, "Export CSV does nothing on Orders",
        "Export CSV does nothing on Orders. I clicked it three times and no file downloaded.", 62,
        priority="high", tags=["orders", "export"],
        consoleLogs=[{"level": "error", "message": "Uncaught TypeError: Cannot read properties of undefined (reading 'map')", "at": _ms_ago(61)}],
        networkLogs=[{"method": "GET", "url": "/api/demo/orders/export", "status": 500, "durationMs": 412, "at": _ms_ago(61.1)}],
        breadcrumbs=[
            {"kind": "navigation", "label": "Opened /orders", "at": _ms_ago(62)},
            {"kind": "click", "label": 'Clicked button "Export CSV"', "at": _ms_ago(61.1)},
        ],
    ))
    store.put("bugs", _bug(
        102, "Revenue chart overlaps the legend on small screens",
        "Revenue chart overlaps the legend on small screens. On my laptop the labels sit on top of each other.",
        60 * 26, priority="low", status="in_progress", assignee="Dawit Haile", tags=["dashboard", "ui"], environment=_env("/"),
    ))
    store.put("bugs", _bug(
        103, "Invite user button stays disabled",
        "Invite user button stays disabled after I fill in the email.", 60 * 5, priority="critical", tags=["users"],
        reporter={"id": "u-samuel", "name": "Samuel Girma", "email": "samuel@example.com", "kind": "user", "verified": True}, environment=_env("/users"),
    ))
    store.put("bugs", _bug(
        104, "Dates show in US format", "Dates show in US format even though my language is set to English (UK).",
        60 * 72, status="resolved", assignee="Liya Tadesse", tags=["settings"], environment=_env("/settings"),
        reporter={"id": "visitor-3f9a1c7d2b6e4f80", "name": "Visitor", "email": "abel.t@example.com", "kind": "visitor", "verified": False},
    ))
    store.next_number("bug_number", 104)  # next real report becomes BUG-105

    store.put("ideas", {
        "id": "seed-idea-1", "title": "Filter orders by region",
        "message": "Let me filter orders by region. We have five warehouses and I always scroll to find mine.",
        "rating": 4, "status": "done", "pageUrl": "http://localhost:5173/orders",
        "reporter": {"id": "u-hana", "name": "Hana Bekele", "kind": "user", "verified": True}, "voters": ["u-hana", "u-samuel", "u-yonas", "u-liya"],
        "notes": [], "createdAt": _ago(60 * 24 * 12), "updatedAt": _ago(60 * 24 * 6),
    })
    store.put("ideas", {
        "id": "seed-idea-2", "title": "Dark mode for late shifts", "message": "A dark mode for late shifts would be great.",
        "rating": 5, "status": "planned", "pageUrl": "http://localhost:5173/",
        "reporter": {"id": "u-samuel", "name": "Samuel Girma", "kind": "user", "verified": True}, "voters": ["u-samuel", "u-yonas", "u-dawit"],
        "notes": [], "createdAt": _ago(60 * 8), "updatedAt": _ago(60 * 8),
    })
    store.put("ideas", {
        "id": "seed-idea-3", "title": "Email me a daily summary of late deliveries",
        "message": "Email me a daily summary of late deliveries so I don't have to check the dashboard.",
        "rating": None, "status": "new", "pageUrl": "http://localhost:5173/",
        "reporter": {"id": "u-yonas", "name": "Yonas Kebede", "kind": "user", "verified": True}, "voters": ["u-yonas"],
        "notes": [], "createdAt": _ago(60 * 30), "updatedAt": _ago(60 * 30),
    })

    store.put("conversations", {
        "id": "seed-convo-1", "subject": "Can't change my notification email",
        "user": {"id": "u-samuel", "name": "Samuel Girma", "email": "samuel@example.com", "kind": "user", "verified": True},
        "status": "open", "assignee": None, "tags": ["settings"], "rating": None,
        "unreadForAgent": 1, "unreadForUser": 0, "firstResponseAt": None,
        "createdAt": _ago(45), "updatedAt": _ago(44),
        "messages": [
            {"id": "m1", "from": "user", "authorName": "Samuel Girma", "text": "Can't change my notification email. The save button spins forever.", "at": _ago(45), "attachment": None},
            {"id": "m2", "from": "ai", "authorName": "Shomri assistant", "text": "Thanks Samuel. Notification emails are changed under Settings → Notifications. If saving keeps spinning, that sounds like a bug, so I've passed this to the team.", "at": _ago(45), "attachment": None},
            {"id": "m3", "from": "system", "authorName": "System", "text": "Your message has been received. We'll contact you as soon as possible.", "at": _ago(45), "attachment": None},
        ],
    })
