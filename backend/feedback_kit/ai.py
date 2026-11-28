"""AI helpers with offline fallbacks.

Provider is chosen from the environment:
- OPENROUTER_API_KEY set -> OpenRouter (any model, OPENROUTER_MODEL, default "openrouter/auto")
- otherwise Anthropic credentials (ANTHROPIC_API_KEY or `ant auth login`) -> Claude
- neither -> rule-based answers drawn from the common questions, so the kit always works.
Force one with FEEDBACK_AI_PROVIDER=openrouter|anthropic|off.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

import anthropic
import httpx

from .text import best_matches

log = logging.getLogger("feedback_kit.ai")
_client: anthropic.Anthropic | None = None
_warned = False
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def provider() -> str:
    forced = os.environ.get("FEEDBACK_AI_PROVIDER", "").lower()
    if forced in ("openrouter", "anthropic", "off"):
        return forced
    if os.environ.get("FEEDBACK_AI_DISABLED") == "1":
        return "off"
    return "openrouter" if os.environ.get("OPENROUTER_API_KEY") else "anthropic"


def _parse_json(text: str) -> dict[str, Any] | None:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0) if m else text)
    except (json.JSONDecodeError, AttributeError):
        return None


def _call(system: str, messages: list[dict[str, Any]], max_tokens: int = 1024, output_format: dict | None = None) -> str | None:
    """One AI request. Returns the text, or None so the caller falls back."""
    if not messages:
        return None
    p = provider()
    if p == "openrouter":
        return _call_openrouter(system, messages, max_tokens, output_format)
    if p == "anthropic":
        return _call_anthropic(system, messages, max_tokens, output_format)
    return None


def _call_openrouter(system: str, messages: list[dict[str, Any]], max_tokens: int, output_format: dict | None) -> str | None:
    if output_format:
        system += "\n\nReply with only a JSON object (no markdown) that matches this JSON schema:\n" + json.dumps(output_format["schema"])
    try:
        res = httpx.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
                "X-Title": os.environ.get("OPENROUTER_APP_NAME", "Feedback kit"),
            },
            json={
                "model": os.environ.get("OPENROUTER_MODEL") or "openrouter/auto",
                "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, *messages],
            },
            timeout=60,
        )
    except httpx.HTTPError as e:
        log.warning("Couldn't reach OpenRouter: %s", e)
        return None
    if res.status_code != 200:
        log.warning("OpenRouter error %s: %s", res.status_code, res.text[:300])
        return None
    try:
        text = (res.json()["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, ValueError):
        log.warning("OpenRouter returned an unexpected response: %s", res.text[:300])
        return None
    return text or None


def _call_anthropic(system: str, messages: list[dict[str, Any]], max_tokens: int, output_format: dict | None) -> str | None:
    global _client, _warned
    output_config: dict[str, Any] = {"effort": "low"}
    if output_format:
        output_config["format"] = output_format
    try:
        if _client is None:
            _client = anthropic.Anthropic()
        response = _client.beta.messages.create(
            model=os.environ.get("FEEDBACK_AI_MODEL", "claude-opus-5-5"),
            max_tokens=max_tokens,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config=output_config,
            system=system,
            messages=messages,
        )
    except anthropic.AuthenticationError:
        log.warning("Anthropic credentials were rejected; using fallback answers.")
        return None
    except anthropic.APIStatusError as e:
        log.warning("Claude API error %s: %s", e.status_code, e.message)
        return None
    except anthropic.APIConnectionError:
        log.warning("Couldn't reach the Claude API; using fallback answers.")
        return None
    except Exception as e:  # missing credentials raise a plain error from the client
        if "authentication" in str(e).lower():
            if not _warned:
                log.warning("No AI key found. Set OPENROUTER_API_KEY in backend/.env for real AI answers; using fallbacks for now.")
                _warned = True
        else:
            log.warning("AI request failed: %s", e)
        return None
    if response.stop_reason == "refusal":
        return None
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    return text or None


def knowledge_text(base: str, faqs: list[dict[str, Any]]) -> str:
    lines = [base.strip()] if base.strip() else []
    for f in faqs:
        lines.append(f"Q: {f['question']}\nA: {f['answer']}")
    return "\n\n".join(lines)


def _history(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = [
        {"role": "user" if m["from"] == "user" else "assistant", "content": m["text"] or "(sent an image)"}
        for m in messages
        if m["from"] in ("user", "ai", "agent")
    ]
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


# --- Support first responder ----------------------------------------------------

def support_reply(messages: list[dict[str, Any]], assistant_name: str, kb: str, faqs: list[dict[str, Any]]) -> tuple[str, str]:
    system = (
        f"You are {assistant_name}, the first responder in the support chat of a web admin portal.\n"
        "Reply to the user's latest message in at most 90 words, in plain text without markdown headings.\n"
        "Use only the facts and common questions below. If they answer the question, give the steps.\n"
        "If they don't, or the user reports a bug, account problem or billing issue, say briefly that a teammate will follow up. "
        "Never invent features, prices or policies.\n\n"
        f"Facts and common questions:\n{knowledge_text(kb, faqs)}"
    )
    text = _call(system, _history(messages))
    if text:
        return text, "ai"
    last = next((m["text"] for m in reversed(messages) if m["from"] == "user"), "")
    return fallback_answer(last, faqs), "fallback"


def fallback_answer(question: str, faqs: list[dict[str, Any]]) -> str:
    matches = best_matches(question, faqs, key=lambda f: f"{f['question']} {f['question']} {f['answer']}", threshold=0.25, limit=1)
    if matches:
        faq = matches[0][1]
        return f"{faq['answer']}\n\nIf that doesn't solve it, a teammate will follow up here."
    return "Thanks for the details. I couldn't find an answer in our help notes, so I've passed this to a teammate who will reply here."


# --- Bug triage for developers -----------------------------------------------------

TRIAGE_SCHEMA = {
    "type": "json_schema",
    "schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "stepsToReproduce": {"type": "array", "items": {"type": "string"}},
            "suspectedCause": {"type": "string"},
            "suggestedPriority": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
            "area": {"type": "string"},
        },
        "required": ["summary", "stepsToReproduce", "suspectedCause", "suggestedPriority", "area"],
        "additionalProperties": False,
    },
}


def triage(bug: dict[str, Any]) -> dict[str, Any]:
    context = {
        "description": bug["description"],
        "reporterPriority": bug["priority"],
        "page": bug["environment"].get("url"),
        "browser": f"{bug['environment'].get('browser')} on {bug['environment'].get('os')}",
        "customData": bug.get("customData") or {},
        "steps": [c["label"] for c in bug["breadcrumbs"][-15:]],
        "consoleErrors": [c["message"][:500] for c in bug["consoleLogs"] if c["level"] in ("error", "warn")][-8:],
        "failedRequests": [f"{n['method']} {n['url']} -> {n['status'] or 'network error'}" for n in bug["networkLogs"] if n["status"] == 0 or n["status"] >= 400][-8:],
    }
    system = (
        "You triage bug reports for a web admin portal's developers. From the report data, write: a one or two sentence "
        "summary of what is broken; numbered reproduction steps based on the user's recorded steps; the most likely cause "
        "based on the console errors and failed requests (say 'Unclear from the logs' if there's no evidence); a priority "
        "(critical = blocks many users or data loss, high = blocks a task, medium = workaround exists, low = cosmetic); "
        "and the product area (page or feature). Be specific and don't speculate beyond the data."
    )
    text = _call(system, [{"role": "user", "content": json.dumps(context, indent=2)}], max_tokens=1500, output_format=TRIAGE_SCHEMA)
    if text:
        data = _parse_json(text)
        if data and data.get("summary") and isinstance(data.get("stepsToReproduce"), list):
            data["source"] = "ai"
            if data.get("suggestedPriority") not in ("low", "medium", "high", "critical"):
                data["suggestedPriority"] = bug["priority"]
            return data
    return _fallback_triage(bug, context)


def _fallback_triage(bug: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    steps = [s for s in ctx["steps"] if not s.startswith("Changed")][-6:] or ["Open the page from the report", "Repeat what the reporter describes"]
    if ctx["failedRequests"]:
        cause = f"The request {ctx['failedRequests'][-1]} failed around the time of the report."
        if ctx["consoleErrors"]:
            cause += f" The page then logged: {ctx['consoleErrors'][-1][:160]}"
    elif ctx["consoleErrors"]:
        cause = f"The page logged an error: {ctx['consoleErrors'][-1][:200]}"
    else:
        cause = "Unclear from the logs. No errors or failed requests were captured."
    priority = bug["priority"]
    if priority in ("low", "medium") and (ctx["failedRequests"] or any("Uncaught" in e for e in ctx["consoleErrors"])):
        priority = "high" if bug["priority"] == "medium" else "medium"
    path = (bug["environment"].get("url") or "").split("//")[-1].split("/", 1)[-1]
    return {
        "summary": bug["title"],
        "stepsToReproduce": steps,
        "suspectedCause": cause,
        "suggestedPriority": priority,
        "area": "/" + path.split("?")[0] if path else "Unknown",
        "source": "fallback",
    }


# --- Draft replies for support agents ------------------------------------------------

def suggest_reply(convo: dict[str, Any], agent_name: str, kb: str, faqs: list[dict[str, Any]]) -> tuple[str, str]:
    first = convo["user"]["name"].split(" ")[0]
    system = (
        f"You draft replies for {agent_name}, a support agent of a web admin portal. Write the next reply to {first} in at most "
        "100 words: warm, specific, plain text, no sign-off. Use only these facts and common questions; if they don't cover "
        "the issue, ask one focused question or say you'll check with the team.\n\n"
        f"{knowledge_text(kb, faqs)}"
    )
    text = _call(system, _history(convo["messages"]))
    if text:
        return text, "ai"
    last = next((m["text"] for m in reversed(convo["messages"]) if m["from"] == "user"), "")
    matches = best_matches(last, faqs, key=lambda f: f"{f['question']} {f['answer']}", threshold=0.25, limit=1)
    if matches:
        return f"Hi {first}, thanks for your patience. {matches[0][1]['answer']} Let me know if that sorts it out.", "fallback"
    return f"Hi {first}, thanks for the details. I'm checking this with the team now and will get back to you here shortly.", "fallback"


# --- Tags for bugs and conversations ------------------------------------------------

TAGS_SCHEMA = {
    "type": "json_schema",
    "schema": {
        "type": "object",
        "properties": {"tags": {"type": "array", "items": {"type": "string"}}},
        "required": ["tags"],
        "additionalProperties": False,
    },
}

# Keyword rules used when no AI is available. Each tag lists words that suggest it.
TAG_RULES: dict[str, tuple[str, ...]] = {
    "export": ("export", "csv", "download", "excel", "report file"),
    "login": ("login", "log in", "sign in", "signin", "password", "locked", "2fa", "sign up", "signup"),
    "permissions": ("permission", "role", "access denied", "not allowed", "can't edit", "cannot edit", "forbidden"),
    "performance": ("slow", "loading", "takes long", "spins", "spinning", "timeout", "timed out", "lag", "freeze"),
    "ui": ("layout", "overlap", "colour", "color", "font", "looks", "misaligned", "dark mode", "hard to see", "contrast"),
    "mobile": ("mobile", "phone", "small screen", "tablet", "responsive"),
    "data": ("wrong number", "missing data", "incorrect", "duplicate", "total", "sync", "out of sync", "inventory"),
    "notifications": ("email", "notification", "alert"),
    "billing": ("invoice", "billing", "payment", "charge", "refund", "price"),
    "crash": ("crash", "blank page", "white screen", "error", "broken", "doesn't load", "won't load"),
    "dates": ("date", "time zone", "timezone", "format"),
    "orders": ("order",),
    "users": ("user", "invite", "teammate"),
    "dashboard": ("dashboard", "chart", "graph"),
    "analytics": ("analytics", "margin", "revenue"),
    "settings": ("setting", "profile", "preference"),
}
AREA_FROM_PATH = {"orders": "orders", "users": "users", "analytics": "analytics", "settings": "settings", "signin": "login", "signup": "login"}


def _clean(tags: list[Any], limit: int = 4) -> list[str]:
    out: list[str] = []
    for t in tags:
        t = re.sub(r"[^a-z0-9 -]", "", str(t).lower()).strip().replace(" ", "-")[:24]
        if t and t not in out:
            out.append(t)
    return out[:limit]


def suggest_tags(text: str, page_url: str, signals: list[str], existing: list[str]) -> tuple[list[str], str]:
    """Pick 1-4 short tags for a bug or conversation. Prefers tags the team already uses."""
    system = (
        "You tag bug reports and support conversations for a web admin portal so the team can sort them. "
        "Return 1 to 4 short lowercase tags (one or two words, hyphenated): the product area (e.g. orders, users, "
        "analytics, settings, login, dashboard) and the kind of problem (e.g. export, performance, ui, data, crash, "
        "permissions, billing, notifications, mobile). Reuse tags from the existing list whenever one fits; only invent "
        "a new tag when none fits.\n\nExisting tags: " + (", ".join(sorted(existing)) or "none yet")
    )
    content = json.dumps({"text": text[:3000], "page": page_url, "signals": signals[:10]})
    reply = _call(system, [{"role": "user", "content": content}], max_tokens=300, output_format=TAGS_SCHEMA)
    if reply:
        data = _parse_json(reply)
        if data and isinstance(data.get("tags"), list):
            tags = _clean(data["tags"])
            if tags:
                return tags, "ai"
    return _fallback_tags(text, page_url, signals), "fallback"


def _fallback_tags(text: str, page_url: str, signals: list[str]) -> list[str]:
    haystack = f" {text} {' '.join(signals)} ".lower()
    tags: list[str] = []
    path = page_url.split("//")[-1].split("/", 1)[-1].split("?")[0].strip("/").split("/")
    for part in reversed(path):  # the most specific page segment wins
        if part in AREA_FROM_PATH:
            tags.append(AREA_FROM_PATH[part])
            break
    for tag, words in TAG_RULES.items():
        if any(w in haystack for w in words):
            tags.append(tag)
    return _clean(tags)
