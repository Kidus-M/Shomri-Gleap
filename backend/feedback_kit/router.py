"""All feedback kit endpoints as one FastAPI router.

Mount it with:  app.include_router(create_feedback_router(FeedbackSettings(...)), prefix="/api/feedback")

Who is reporting comes from the server, never from the request body:
- `settings.identify(request)` returns the signed-in user (e.g. from a JWT), or None.
- Anyone else is a visitor, identified by a random id the widget keeps in the
  `X-Feedback-Visitor` header. Visitors may add a name and email, marked unverified.
- Hub endpoints (everything the team uses) require `settings.is_staff(user)`.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai
from .seed import seed
from .store import Store, new_id, now_iso
from .text import best_matches, similarity, title_from

log = logging.getLogger("feedback_kit")

BugStatus = Literal["open", "in_progress", "resolved", "closed"]
Priority = Literal["low", "medium", "high", "critical"]
IdeaStatus = Literal["new", "planned", "in_progress", "done", "declined"]
ConvoStatus = Literal["open", "waiting", "closed"]
STATUS_LABEL = {"open": "Open", "in_progress": "In progress", "resolved": "Resolved", "closed": "Closed"}
VISITOR_HEADER = "x-feedback-visitor"
VISITOR_ID = re.compile(r"^visitor-[a-z0-9]{12,40}$")

Identity = dict[str, Any]


@dataclass
class FeedbackSettings:
    data_dir: str
    assistant_name: str = "Support assistant"
    knowledge_base: str = ""
    received_message: str = "Your message has been received. We'll contact you as soon as possible."
    webhook_url: str | None = None  # Slack-compatible incoming webhook for new bugs and chats
    seed_demo_data: bool = True
    # Returns the signed-in user ({id, name, email, role, ...}) for a request, or None for a visitor.
    identify: Callable[[Request], Optional[Identity]] | None = None
    # Decides who may use the hub. Without `identify`, the hub is open (local testing only).
    is_staff: Callable[[Identity], bool] = lambda user: user.get("role") == "staff"
    # Names that can be assigned bugs and conversations.
    team: Callable[[], list[str]] = lambda: []
    extra: dict[str, Any] = field(default_factory=dict)


# --- request bodies -------------------------------------------------------------

class Contact(BaseModel):
    """Optional details a visitor (not signed in) can leave so the team can reply."""
    name: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=200)


class NewBug(BaseModel):
    description: str = Field(min_length=5, max_length=5000)
    priority: Priority = "medium"
    contact: Optional[Contact] = None
    screenshotDataUrl: Optional[str] = None
    replayEvents: list[Any] = []
    environment: dict[str, Any] = {}
    customData: dict[str, Any] = {}
    consoleLogs: list[dict[str, Any]] = []
    networkLogs: list[dict[str, Any]] = []
    breadcrumbs: list[dict[str, Any]] = []


class BugPatch(BaseModel):
    status: Optional[BugStatus] = None
    priority: Optional[Priority] = None
    assignee: Optional[str] = None
    tags: Optional[list[str]] = None
    title: Optional[str] = Field(default=None, max_length=140)
    duplicateOf: Optional[str] = None


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class NewIdea(BaseModel):
    message: str = Field(min_length=3, max_length=5000)
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    pageUrl: str = ""
    contact: Optional[Contact] = None


class IdeaPatch(BaseModel):
    status: Optional[IdeaStatus] = None
    title: Optional[str] = Field(default=None, max_length=140)


class NewConversation(BaseModel):
    text: str = Field(default="", max_length=5000)
    attachmentDataUrl: Optional[str] = None
    contact: Optional[Contact] = None


class NewMessage(BaseModel):
    text: str = Field(default="", max_length=5000)
    attachmentDataUrl: Optional[str] = None


class ConvoPatch(BaseModel):
    status: Optional[ConvoStatus] = None
    assignee: Optional[str] = None
    tags: Optional[list[str]] = None


class Rating(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


class FaqBody(BaseModel):
    category: str = Field(min_length=1, max_length=60)
    question: str = Field(min_length=3, max_length=300)
    answer: str = Field(min_length=3, max_length=4000)


class FaqFeedback(BaseModel):
    helpful: bool


class NewsBody(BaseModel):
    title: str = Field(min_length=2, max_length=140)
    body: str = Field(min_length=2, max_length=2000)
    tag: str = Field(default="New", max_length=30)


class MacroBody(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=3000)


# --- helpers -----------------------------------------------------------------------

def _clean_tags(tags: list[str]) -> list[str]:
    seen: list[str] = []
    for t in tags:
        t = t.strip().lower()[:30]
        if t and t not in seen:
            seen.append(t)
    return seen[:12]


def _failed_paths(bug: dict[str, Any]) -> set[str]:
    return {n["url"].split("?")[0] for n in bug["networkLogs"] if n.get("status", 0) == 0 or n.get("status", 0) >= 400}


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _404(what: str):
    raise HTTPException(404, f"{what} not found")


class Caller:
    """Who is making a request: a signed-in user, a visitor, or nobody we can recognise."""

    def __init__(self, user: Identity | None, visitor_id: str | None, staff: bool):
        self.user = user
        self.visitor_id = visitor_id
        self.staff = staff

    @property
    def key(self) -> str | None:
        """The id that owns this caller's reports and votes."""
        return self.user["id"] if self.user else self.visitor_id

    def reporter(self, contact: Contact | None) -> dict[str, Any]:
        if self.user:
            return {
                "id": self.user["id"], "name": self.user["name"], "email": self.user.get("email"),
                "kind": "user", "verified": True, "role": self.user.get("role"), "title": self.user.get("title"),
            }
        if not self.visitor_id:
            raise HTTPException(400, "Missing visitor id. Reload the page and try again.")
        email = (contact.email or "").strip() if contact else ""
        if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            raise HTTPException(422, "Enter a valid email address, or leave it empty.")
        name = (contact.name or "").strip() if contact else ""
        return {"id": self.visitor_id, "name": name or "Visitor", "email": email or None, "kind": "visitor", "verified": False}

    def owns(self, reporter: dict[str, Any]) -> bool:
        return self.key is not None and reporter.get("id") == self.key


def create_feedback_router(settings: FeedbackSettings) -> APIRouter:
    store = Store(settings.data_dir)
    if settings.seed_demo_data and store.is_empty():
        seed(store)
    router = APIRouter(tags=["feedback"])
    if settings.identify is None:
        log.warning("feedback_kit: no identify() configured, so the hub endpoints are open to anyone. Use this only locally.")

    # --- who is calling ----------------------------------------------------------
    def caller(request: Request) -> Caller:
        user = settings.identify(request) if settings.identify else None
        visitor = request.headers.get(VISITOR_HEADER, "").strip().lower()
        staff = settings.identify is None or bool(user and settings.is_staff(user))
        return Caller(user, visitor if VISITOR_ID.match(visitor) else None, staff)

    def staff_only(c: Caller = Depends(caller)) -> Caller:
        if not c.staff:
            raise HTTPException(401 if not c.user else 403, "Sign in with a staff account to use the feedback hub.")
        return c

    def actor_name(c: Caller) -> str:
        return c.user["name"] if c.user else "Team"

    def notify(text: str) -> None:
        if not settings.webhook_url:
            return

        def send() -> None:
            try:
                req = urllib.request.Request(settings.webhook_url, data=json.dumps({"text": text}).encode(), headers={"Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=5).close()
            except Exception as e:
                log.warning("Webhook failed: %s", e)

        threading.Thread(target=send, daemon=True).start()

    def faqs() -> list[dict[str, Any]]:
        return sorted(store.all("faqs"), key=lambda f: f.get("order", 0))

    def must(coll: str, doc_id: str) -> dict[str, Any]:
        doc = store.get(coll, doc_id)
        if not doc:
            raise HTTPException(404, f"{coll[:-1].capitalize()} not found")
        return doc

    def existing_tags() -> list[str]:
        tags: set[str] = set()
        for b in store.all("bugs"):
            tags.update(b.get("tags", []))
        for x in store.all("conversations"):
            tags.update(x.get("tags", []))
        return sorted(tags)

    def apply_ai_tags(coll: str, doc_id: str, tags: list[str], source: str, log_activity: bool) -> dict[str, Any] | None:
        """Add suggested tags without removing any the team set by hand."""
        def change(d: dict[str, Any]) -> None:
            new = [t for t in tags if t not in d.get("tags", [])]
            d["tags"] = _clean_tags(d.get("tags", []) + new)
            d["aiTags"] = sorted(set(d.get("aiTags", [])) | {t for t in tags if t in d["tags"]})
            d["tagSource"] = source
            if new and log_activity:
                who = "AI" if source == "ai" else "Keyword rules"
                d["activity"].append({"at": now_iso(), "text": f"{who} added tags: {', '.join(new)}"})
        return store.update(coll, doc_id, change)

    def auto_tag_bug(bug_id: str) -> None:
        bug = store.get("bugs", bug_id)
        if not bug:
            return
        signals = [f"{n['method']} {n['url']} -> {n['status']}" for n in bug["networkLogs"] if n.get("status", 0) == 0 or n.get("status", 0) >= 400]
        signals += [c["message"][:160] for c in bug["consoleLogs"] if c.get("level") == "error"]
        tags, source = ai.suggest_tags(bug["description"], bug["environment"].get("url", ""), signals, existing_tags())
        apply_ai_tags("bugs", bug_id, tags, source, log_activity=True)

    def auto_tag_conversation(cid: str) -> None:
        convo = store.get("conversations", cid)
        if not convo:
            return
        text = " ".join(m["text"] for m in convo["messages"] if m["from"] == "user")
        tags, source = ai.suggest_tags(text, "", [], existing_tags())
        apply_ai_tags("conversations", cid, tags, source, log_activity=False)

    def public_idea(i: dict[str, Any], c: Caller) -> dict[str, Any]:
        """Ideas as other customers may see them: no emails, no voter ids."""
        out = {k: v for k, v in i.items() if k not in ("voters", "notes", "reporter")}
        out["reporter"] = {"name": i["reporter"]["name"].split(" ")[0], "kind": i["reporter"].get("kind", "user")}
        out["votes"] = len(i["voters"])
        out["voted"] = c.key in i["voters"] if c.key else False
        if c.staff:
            out["voters"] = i["voters"]
            out["reporter"] = i["reporter"]
        return out

    def public_bug(b: dict[str, Any]) -> dict[str, Any]:
        """A reporter's view of their own bug: no team notes or internal fields."""
        keep = ("id", "number", "title", "description", "status", "screenshot", "replies", "duplicateOf", "reporterUnread", "createdAt", "updatedAt", "reporter")
        return {k: b.get(k) for k in keep}

    def public_convo(c: dict[str, Any]) -> dict[str, Any]:
        """A customer's view of a conversation: internal notes removed."""
        out = dict(c)
        out["messages"] = [m for m in c["messages"] if m["from"] != "note"]
        out.pop("assignee", None)
        out.pop("tags", None)
        return out

    # ---------------------------------------------------------------- identity
    @router.get("/me")
    def me(c: Caller = Depends(caller)):
        """What the widget needs to know about the person using it."""
        if c.user:
            return {"kind": "user", "id": c.user["id"], "name": c.user["name"], "email": c.user.get("email"), "role": c.user.get("role"), "staff": c.staff}
        return {"kind": "visitor", "id": c.visitor_id, "name": None, "email": None, "role": None, "staff": False}

    @router.post("/me/claim")
    def claim_visitor_items(c: Caller = Depends(caller)):
        """After a visitor signs in, move what they sent as a visitor onto their account."""
        if not c.user or not c.visitor_id:
            return {"moved": 0}
        reporter = c.reporter(None)
        moved = 0
        for coll, key in (("bugs", "reporter"), ("ideas", "reporter"), ("conversations", "user")):
            for doc in store.all(coll):
                if doc[key].get("id") == c.visitor_id:
                    if coll == "bugs":
                        was = doc[key].get("email") or "no email"
                        doc["activity"].append({"at": now_iso(), "text": f"The visitor ({was}) signed in as {reporter['name']}, so this report moved to their account"})
                    doc[key] = reporter
                    if coll == "ideas":
                        doc["voters"] = [c.user["id"] if v == c.visitor_id else v for v in doc["voters"]]
                    store.put(coll, doc)
                    moved += 1
        for idea in store.all("ideas"):  # votes cast as a visitor
            if c.visitor_id in idea["voters"]:
                idea["voters"] = list(dict.fromkeys(c.user["id"] if v == c.visitor_id else v for v in idea["voters"]))
                store.put("ideas", idea)
        return {"moved": moved}

    @router.get("/me/bugs")
    def my_bugs(c: Caller = Depends(caller)):
        if not c.key:
            return []
        return [public_bug(b) for b in store.all("bugs") if b["reporter"]["id"] == c.key]

    @router.get("/me/bugs/{bug_id}")
    def my_bug(bug_id: str, c: Caller = Depends(caller)):
        bug = must("bugs", bug_id)
        if not c.owns(bug["reporter"]):
            raise HTTPException(404, "Bug not found")
        return public_bug(store.update("bugs", bug_id, lambda b: b.update(reporterUnread=0)))

    @router.get("/me/conversations")
    def my_conversations(c: Caller = Depends(caller)):
        if not c.key:
            return []
        mine = [public_convo(x) for x in store.all("conversations") if x["user"]["id"] == c.key]
        return sorted(mine, key=lambda x: x["updatedAt"], reverse=True)

    @router.get("/me/conversations/{cid}")
    def my_conversation(cid: str, c: Caller = Depends(caller)):
        convo = must("conversations", cid)
        if not c.owns(convo["user"]):
            raise HTTPException(404, "Conversation not found")
        return public_convo(store.update("conversations", cid, lambda x: x.update(unreadForUser=0)))

    @router.get("/team")
    def team(_: Caller = Depends(staff_only)):
        return settings.team()

    # ---------------------------------------------------------------- bugs
    @router.post("/bugs", status_code=201)
    def create_bug(p: NewBug, background: BackgroundTasks, c: Caller = Depends(caller)):
        reporter = c.reporter(p.contact)
        bug_id = new_id()
        screenshot = store.save_image(p.screenshotDataUrl, bug_id) if p.screenshotDataUrl else None
        replay = None
        duration = None
        events = p.replayEvents[-60000:]
        if len(events) > 2:
            store.save_replay(bug_id, events)
            replay = bug_id
            stamps = [e.get("timestamp") for e in events if isinstance(e, dict) and e.get("timestamp")]
            duration = (max(stamps) - min(stamps)) if stamps else None
        created = now_iso()
        who = f"{reporter['name']} (signed in)" if reporter["kind"] == "user" else f"a visitor{' ' + reporter['email'] if reporter['email'] else ''}"
        bug = {
            "id": bug_id, "number": store.next_number("bug_number", 101),
            "title": title_from(p.description), "description": p.description.strip(),
            "status": "open", "priority": p.priority, "tags": [], "assignee": None,
            "reporter": reporter, "screenshot": screenshot, "replay": replay, "replayDurationMs": duration,
            "environment": p.environment, "customData": {k: str(v)[:200] for k, v in list(p.customData.items())[:30]},
            "consoleLogs": p.consoleLogs[-150:], "networkLogs": p.networkLogs[-80:], "breadcrumbs": p.breadcrumbs[-40:],
            "notes": [], "replies": [], "activity": [{"at": created, "text": f"Reported by {who} from the widget"}],
            "duplicateOf": None, "triage": None, "reporterUnread": 0, "createdAt": created, "updatedAt": created,
        }
        store.put("bugs", bug)
        notify(f":beetle: New bug BUG-{bug['number']} ({bug['priority']}): {bug['title']} — from {who}")
        background.add_task(auto_tag_bug, bug_id)  # after the response, so sending stays instant
        return public_bug(bug)

    @router.get("/bugs")
    def list_bugs(_: Caller = Depends(staff_only)):
        return store.all("bugs")

    @router.get("/bugs/{bug_id}")
    def get_bug(bug_id: str, _: Caller = Depends(staff_only)):
        return must("bugs", bug_id)

    @router.patch("/bugs/{bug_id}")
    def patch_bug(bug_id: str, p: BugPatch, c: Caller = Depends(staff_only)):
        actor = actor_name(c)

        def change(b: dict[str, Any]) -> None:
            t = now_iso()
            if p.status and p.status != b["status"]:
                b["activity"].append({"at": t, "text": f"{actor} moved it to {STATUS_LABEL[p.status]}"})
                b["status"] = p.status
                b["reporterUnread"] += 1  # the reporter sees status changes in "My reports"
            if p.priority and p.priority != b["priority"]:
                b["activity"].append({"at": t, "text": f"{actor} set priority to {p.priority}"})
                b["priority"] = p.priority
            if p.assignee is not None and p.assignee != (b.get("assignee") or ""):
                b["activity"].append({"at": t, "text": f"{actor} assigned it to {p.assignee}" if p.assignee else f"{actor} removed the assignee"})
                b["assignee"] = p.assignee or None
            if p.tags is not None:
                b["tags"] = _clean_tags(p.tags)
            if p.title and p.title.strip():
                b["title"] = p.title.strip()
            if p.duplicateOf is not None:
                if p.duplicateOf:
                    target = must("bugs", p.duplicateOf)
                    b["duplicateOf"] = target["id"]
                    b["status"] = "closed"
                    b["activity"].append({"at": t, "text": f"{actor} closed it as a duplicate of BUG-{target['number']}"})
                    b["reporterUnread"] += 1
                else:
                    b["duplicateOf"] = None
            b["updatedAt"] = t

        return store.update("bugs", bug_id, change) or _404("Bug")

    @router.post("/bugs/{bug_id}/notes")
    def add_bug_note(bug_id: str, p: Text, c: Caller = Depends(staff_only)):
        def change(b):
            b["notes"].append({"id": new_id(), "author": actor_name(c), "text": p.text.strip(), "at": now_iso()})
            b["updatedAt"] = now_iso()
        return store.update("bugs", bug_id, change) or _404("Bug")

    @router.post("/bugs/{bug_id}/replies")
    def reply_to_reporter(bug_id: str, p: Text, c: Caller = Depends(staff_only)):
        """A message the reporter sees under "My reports" in the widget."""
        def change(b):
            b["replies"].append({"id": new_id(), "author": actor_name(c), "text": p.text.strip(), "at": now_iso()})
            b["activity"].append({"at": now_iso(), "text": f"{actor_name(c)} replied to the reporter"})
            b["reporterUnread"] += 1
            b["updatedAt"] = now_iso()
        return store.update("bugs", bug_id, change) or _404("Bug")

    @router.post("/bugs/{bug_id}/triage")
    def run_triage(bug_id: str, _: Caller = Depends(staff_only)):
        bug = must("bugs", bug_id)
        result = ai.triage(bug)
        result["at"] = now_iso()
        store.update("bugs", bug_id, lambda b: b.update(triage=result))
        auto_tag_bug(bug_id)
        return store.get("bugs", bug_id)

    @router.post("/bugs/auto-tag")
    def auto_tag_untagged(_: Caller = Depends(staff_only)):
        """Tag every bug that has no tags yet (e.g. reports from before tagging was on)."""
        untagged = [b["id"] for b in store.all("bugs") if not b.get("tags")]
        for bug_id in untagged:
            auto_tag_bug(bug_id)
        return {"tagged": len(untagged)}

    @router.get("/bugs/{bug_id}/similar")
    def similar_bugs(bug_id: str, _: Caller = Depends(staff_only)):
        bug = must("bugs", bug_id)
        failed = _failed_paths(bug)
        out = []
        for other in store.all("bugs"):
            if other["id"] == bug_id:
                continue
            score = similarity(f"{bug['title']} {bug['description']}", f"{other['title']} {other['description']}")
            shared = failed & _failed_paths(other)
            if shared:
                score += 0.4
            if score >= 0.2:
                out.append({
                    "id": other["id"], "number": other["number"], "title": other["title"], "status": other["status"],
                    "score": round(min(score, 1), 2), "reason": f"Same failing request {next(iter(shared))}" if shared else "Similar wording",
                })
        return sorted(out, key=lambda o: o["score"], reverse=True)[:5]

    # ---------------------------------------------------------------- ideas
    @router.get("/ideas")
    def list_ideas(c: Caller = Depends(caller)):
        ideas = store.all("ideas") if c.staff else [i for i in store.all("ideas") if i["status"] != "declined"]
        ideas.sort(key=lambda i: (len(i["voters"]), i["createdAt"]), reverse=True)
        return [public_idea(i, c) for i in ideas]

    @router.get("/ideas/similar")
    def similar_ideas(q: str = Query("", max_length=500), c: Caller = Depends(caller)):
        matches = best_matches(q, [i for i in store.all("ideas") if i["status"] != "declined"], key=lambda i: f"{i['title']} {i['message']}", threshold=0.3, limit=3)
        return [public_idea(i, c) for _, i in matches]

    @router.post("/ideas", status_code=201)
    def create_idea(p: NewIdea, c: Caller = Depends(caller)):
        reporter = c.reporter(p.contact)
        idea = {
            "id": new_id(), "title": title_from(p.message), "message": p.message.strip(), "rating": p.rating,
            "status": "new", "pageUrl": p.pageUrl[:500], "reporter": reporter, "voters": [reporter["id"]],
            "notes": [], "createdAt": now_iso(), "updatedAt": now_iso(),
        }
        store.put("ideas", idea)
        notify(f":bulb: New idea from {reporter['name']}: {idea['title']}")
        return public_idea(idea, c)

    @router.post("/ideas/{idea_id}/vote")
    def vote_idea(idea_id: str, c: Caller = Depends(caller)):
        if not c.key:
            raise HTTPException(400, "Missing visitor id. Reload the page and try again.")

        def change(i):
            if c.key in i["voters"]:
                i["voters"].remove(c.key)
            else:
                i["voters"].append(c.key)
        idea = store.update("ideas", idea_id, change) or _404("Idea")
        return public_idea(idea, c)

    @router.patch("/ideas/{idea_id}")
    def patch_idea(idea_id: str, p: IdeaPatch, c: Caller = Depends(staff_only)):
        def change(i):
            if p.status:
                i["status"] = p.status
            if p.title:
                i["title"] = p.title.strip()
            i["updatedAt"] = now_iso()
        return public_idea(store.update("ideas", idea_id, change) or _404("Idea"), c)

    # ---------------------------------------------------------------- conversations
    def _message(sender: str, author: str, text: str, attachment: str | None = None) -> dict[str, Any]:
        return {"id": new_id(), "from": sender, "authorName": author, "text": text, "at": now_iso(), "attachment": attachment}

    @router.post("/conversations", status_code=201)
    def start_conversation(p: NewConversation, background: BackgroundTasks, c: Caller = Depends(caller)):
        if not p.text.strip() and not p.attachmentDataUrl:
            raise HTTPException(400, "Write a message first.")
        user = c.reporter(p.contact)
        cid = new_id()
        attachment = store.save_image(p.attachmentDataUrl, f"{cid}-{new_id()[:6]}") if p.attachmentDataUrl else None
        first = _message("user", user["name"], p.text.strip(), attachment)
        reply, _ = ai.support_reply([first], settings.assistant_name, settings.knowledge_base, faqs())
        convo = {
            "id": cid, "subject": title_from(p.text) if p.text.strip() else "Screenshot from user",
            "user": user, "status": "open", "assignee": None, "tags": [], "rating": None,
            "messages": [first, _message("ai", settings.assistant_name, reply), _message("system", "System", settings.received_message)],
            "unreadForAgent": 1, "unreadForUser": 0, "firstResponseAt": None, "createdAt": now_iso(), "updatedAt": now_iso(),
        }
        store.put("conversations", convo)
        notify(f":speech_balloon: New support message from {user['name']} ({'signed in' if user['kind'] == 'user' else 'visitor'}): {convo['subject']}")
        background.add_task(auto_tag_conversation, cid)
        return public_convo(convo)

    @router.post("/conversations/{cid}/messages")
    def customer_message(cid: str, p: NewMessage, c: Caller = Depends(caller)):
        """A message from the customer who owns the conversation."""
        if not p.text.strip() and not p.attachmentDataUrl:
            raise HTTPException(400, "Write a message first.")
        convo = must("conversations", cid)
        if not c.owns(convo["user"]):
            raise HTTPException(404, "Conversation not found")
        attachment = store.save_image(p.attachmentDataUrl, f"{cid}-{new_id()[:6]}") if p.attachmentDataUrl else None

        def change(x):
            msg = _message("user", x["user"]["name"], p.text.strip(), attachment)
            x["messages"].append(msg)
            x["updatedAt"] = msg["at"]
            x["unreadForAgent"] += 1
            x["status"] = "open"

        convo = store.update("conversations", cid, change)
        if not any(m["from"] == "agent" for m in convo["messages"]):  # the AI answers until a teammate joins
            reply, _ = ai.support_reply(convo["messages"], settings.assistant_name, settings.knowledge_base, faqs())
            convo = store.update("conversations", cid, lambda x: (x["messages"].append(_message("ai", settings.assistant_name, reply)), x.update(updatedAt=now_iso())))
        return public_convo(convo)

    @router.post("/conversations/{cid}/rating")
    def rate_conversation(cid: str, p: Rating, c: Caller = Depends(caller)):
        convo = must("conversations", cid)
        if not c.owns(convo["user"]):
            raise HTTPException(404, "Conversation not found")
        return public_convo(store.update("conversations", cid, lambda x: x.update(rating={"score": p.rating, "comment": p.comment.strip(), "at": now_iso()})))

    @router.get("/conversations")
    def list_conversations(_: Caller = Depends(staff_only)):
        return sorted(store.all("conversations"), key=lambda x: x["updatedAt"], reverse=True)

    @router.get("/conversations/{cid}")
    def get_conversation(cid: str, _: Caller = Depends(staff_only)):
        return store.update("conversations", cid, lambda x: x.update(unreadForAgent=0)) or _404("Conversation")

    @router.post("/conversations/{cid}/replies")
    def agent_reply(cid: str, p: NewMessage, c: Caller = Depends(staff_only)):
        if not p.text.strip() and not p.attachmentDataUrl:
            raise HTTPException(400, "Write a message first.")

        def change(x):
            msg = _message("agent", actor_name(c), p.text.strip())
            x["messages"].append(msg)
            x["updatedAt"] = msg["at"]
            x["unreadForUser"] += 1
            x["status"] = "waiting"
            x["firstResponseAt"] = x.get("firstResponseAt") or msg["at"]
            x["assignee"] = x.get("assignee") or actor_name(c)
        return store.update("conversations", cid, change) or _404("Conversation")

    @router.post("/conversations/{cid}/notes")
    def add_internal_note(cid: str, p: Text, c: Caller = Depends(staff_only)):
        """Internal notes appear in the agent's thread only, never to the customer."""
        return store.update("conversations", cid, lambda x: x["messages"].append(_message("note", actor_name(c), p.text.strip()))) or _404("Conversation")

    @router.patch("/conversations/{cid}")
    def patch_conversation(cid: str, p: ConvoPatch, _: Caller = Depends(staff_only)):
        def change(x):
            if p.status and p.status != x["status"]:
                x["status"] = p.status
                if p.status == "closed":
                    x["messages"].append(_message("system", "System", "This conversation was closed by the support team."))
                    x["unreadForUser"] += 1
            if p.assignee is not None:
                x["assignee"] = p.assignee or None
            if p.tags is not None:
                x["tags"] = _clean_tags(p.tags)
            x["updatedAt"] = now_iso()
        return store.update("conversations", cid, change) or _404("Conversation")

    @router.post("/conversations/{cid}/suggest")
    def suggest(cid: str, c: Caller = Depends(staff_only)):
        convo = must("conversations", cid)
        text, source = ai.suggest_reply(convo, actor_name(c), settings.knowledge_base, faqs())
        return {"text": text, "source": source}

    @router.get("/conversations/{cid}/context")
    def customer_context(cid: str, _: Caller = Depends(staff_only)):
        """Everything else this customer has sent, for the agent's side panel."""
        convo = must("conversations", cid)
        uid = convo["user"]["id"]
        return {
            "user": convo["user"],
            "bugs": [{"id": b["id"], "number": b["number"], "title": b["title"], "status": b["status"], "createdAt": b["createdAt"]} for b in store.all("bugs") if b["reporter"]["id"] == uid][:8],
            "ideas": [{"id": i["id"], "title": i["title"], "status": i["status"], "votes": len(i["voters"])} for i in store.all("ideas") if i["reporter"]["id"] == uid][:8],
            "conversations": [{"id": x["id"], "subject": x["subject"], "status": x["status"], "updatedAt": x["updatedAt"]} for x in store.all("conversations") if x["user"]["id"] == uid and x["id"] != cid][:8],
        }

    # ---------------------------------------------------------------- help content
    @router.get("/faqs")
    def list_faqs(q: str = Query("", max_length=300)):
        items = faqs()
        if q.strip():
            return [f for _, f in best_matches(q, items, key=lambda f: f"{f['question']} {f['question']} {f['category']} {f['answer']}", threshold=0.15, limit=8)]
        return items

    @router.post("/faqs/{fid}/view")
    def view_faq(fid: str):
        return store.update("faqs", fid, lambda f: f.update(views=f.get("views", 0) + 1)) or _404("Question")

    @router.post("/faqs/{fid}/feedback")
    def faq_feedback(fid: str, p: FaqFeedback):
        key = "helpful" if p.helpful else "notHelpful"
        return store.update("faqs", fid, lambda f: f.update({key: f.get(key, 0) + 1})) or _404("Question")

    @router.post("/faqs", status_code=201)
    def create_faq(p: FaqBody, _: Caller = Depends(staff_only)):
        doc = {"id": new_id(), **p.model_dump(), "order": len(faqs()), "helpful": 0, "notHelpful": 0, "views": 0, "createdAt": now_iso(), "updatedAt": now_iso()}
        return store.put("faqs", doc)

    @router.patch("/faqs/{fid}")
    def update_faq(fid: str, p: FaqBody, _: Caller = Depends(staff_only)):
        return store.update("faqs", fid, lambda f: f.update(**p.model_dump(), updatedAt=now_iso())) or _404("Question")

    @router.delete("/faqs/{fid}")
    def delete_faq(fid: str, _: Caller = Depends(staff_only)):
        if not store.delete("faqs", fid):
            raise HTTPException(404, "Question not found")
        return {"ok": True}

    @router.get("/announcements")
    def list_news():
        return store.all("announcements")

    @router.post("/announcements", status_code=201)
    def create_news(p: NewsBody, _: Caller = Depends(staff_only)):
        return store.put("announcements", {"id": new_id(), **p.model_dump(), "createdAt": now_iso()})

    @router.delete("/announcements/{nid}")
    def delete_news(nid: str, _: Caller = Depends(staff_only)):
        if not store.delete("announcements", nid):
            raise HTTPException(404, "Announcement not found")
        return {"ok": True}

    @router.get("/macros")
    def list_macros(_: Caller = Depends(staff_only)):
        return sorted(store.all("macros"), key=lambda m: m["createdAt"])

    @router.post("/macros", status_code=201)
    def create_macro(p: MacroBody, _: Caller = Depends(staff_only)):
        return store.put("macros", {"id": new_id(), **p.model_dump(), "createdAt": now_iso()})

    @router.delete("/macros/{mid}")
    def delete_macro(mid: str, _: Caller = Depends(staff_only)):
        if not store.delete("macros", mid):
            raise HTTPException(404, "Saved reply not found")
        return {"ok": True}

    # ---------------------------------------------------------------- files
    @router.get("/files/{name}")
    def get_file(name: str):
        # Names are random and unguessable; they're shared only with the reporter and the team.
        path = store.upload_path(name)
        if not path:
            raise HTTPException(404, "File not found")
        return FileResponse(path, headers={"Cache-Control": "private, max-age=86400"})

    @router.get("/replays/{replay_id}")
    def get_replay(replay_id: str, _: Caller = Depends(staff_only)):
        events = store.read_replay(replay_id)
        if events is None:
            raise HTTPException(404, "Replay not found")
        return {"events": events}

    # ---------------------------------------------------------------- numbers
    @router.get("/stats")
    def stats(_: Caller = Depends(staff_only)):
        return {
            "openBugs": sum(1 for b in store.all("bugs") if b["status"] in ("open", "in_progress")),
            "newIdeas": sum(1 for i in store.all("ideas") if i["status"] == "new"),
            "unreadConversations": sum(1 for x in store.all("conversations") if x["unreadForAgent"] > 0),
        }

    @router.get("/overview")
    def overview(_: Caller = Depends(staff_only)):
        bugs, ideas, convos, faq_items = store.all("bugs"), store.all("ideas"), store.all("conversations"), faqs()
        week_ago = datetime.now(timezone.utc) - timedelta(days=7)
        open_bugs = [b for b in bugs if b["status"] in ("open", "in_progress")]
        first_responses = [(_parse(x["firstResponseAt"]) - _parse(x["createdAt"])).total_seconds() / 60 for x in convos if x.get("firstResponseAt")]
        ratings = [x["rating"]["score"] for x in convos if x.get("rating")]
        failing: dict[str, int] = {}
        for b in open_bugs:
            for path in _failed_paths(b):
                failing[path] = failing.get(path, 0) + 1
        return {
            "bugsByPriority": {p: sum(1 for b in open_bugs if b["priority"] == p) for p in ("critical", "high", "medium", "low")},
            "bugsByStatus": {s: sum(1 for b in bugs if b["status"] == s) for s in STATUS_LABEL},
            "newBugsThisWeek": sum(1 for b in bugs if _parse(b["createdAt"]) >= week_ago),
            "unassignedBugs": sum(1 for b in open_bugs if not b.get("assignee")),
            "visitorReports": sum(1 for b in open_bugs if b["reporter"].get("kind") == "visitor"),
            "openConversations": sum(1 for x in convos if x["status"] == "open"),
            "waitingConversations": sum(1 for x in convos if x["status"] == "waiting"),
            "avgFirstResponseMinutes": round(sum(first_responses) / len(first_responses), 1) if first_responses else None,
            "csatAverage": round(sum(ratings) / len(ratings), 2) if ratings else None,
            "csatCount": len(ratings),
            "topFailingRequests": sorted(({"path": k, "bugs": v} for k, v in failing.items()), key=lambda x: x["bugs"], reverse=True)[:5],
            "topIdeas": [{"id": i["id"], "title": i["title"], "votes": len(i["voters"]), "status": i["status"]}
                         for i in sorted(ideas, key=lambda i: len(i["voters"]), reverse=True)[:5]],
            "topFaqs": [{"id": f["id"], "question": f["question"], "views": f.get("views", 0), "helpful": f.get("helpful", 0), "notHelpful": f.get("notHelpful", 0)}
                        for f in sorted(faq_items, key=lambda f: f.get("views", 0), reverse=True)[:5]],
        }

    return router
