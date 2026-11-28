"""Shomri Admin demo API: accounts, the feedback kit and a few demo endpoints."""

import asyncio
import logging
import os
import random
import secrets
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from feedback_kit import FeedbackSettings, create_feedback_router
from feedback_kit.env import load_env

from .auth import create_auth

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("shomri")

BASE = Path(__file__).resolve().parent.parent
ENV_FILE = BASE / ".env"
load_env(ENV_FILE)
DATA_DIR = Path(os.environ.get("FEEDBACK_DATA_DIR", str(BASE / ".feedback-data")))

app = FastAPI(title="Shomri Admin API")

origins = [o for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

# --- accounts ------------------------------------------------------------------
auth_router, identify, users = create_auth(DATA_DIR, secure_cookies=os.environ.get("SECURE_COOKIES") == "1")
app.include_router(auth_router)

# The first staff account. Its password lives in backend/.env (DEMO_STAFF_PASSWORD),
# generated on first run if missing.
if not users.has_staff():
    password = os.environ.get("DEMO_STAFF_PASSWORD")
    if not password:
        password = secrets.token_urlsafe(12)
        with ENV_FILE.open("a", encoding="utf-8") as f:
            f.write(f"\n# Demo staff sign-in (created on first run)\nDEMO_STAFF_EMAIL=kidus@shomri.example\nDEMO_STAFF_PASSWORD={password}\n")
    users.create("kidus@shomri.example", "Kidus Mesfin", password, role="staff", title="Head of technical support")
    log.info("Created the staff account kidus@shomri.example. Its password is in backend/.env.")

# --- feedback kit ----------------------------------------------------------------
app.include_router(
    create_feedback_router(
        FeedbackSettings(
            data_dir=str(DATA_DIR),
            assistant_name="Shomri assistant",
            webhook_url=os.environ.get("FEEDBACK_WEBHOOK_URL") or None,
            identify=identify,
            is_staff=lambda user: user.get("role") == "staff",
            team=lambda: users.staff_names() + ["Dawit Haile", "Liya Tadesse", "Yonas Kebede"],
            knowledge_base="""
- Shomri is an operations platform for managing orders, customers, deliveries and reporting across warehouses.
- Anyone can create a free account from the Sign up page; staff accounts are set up by the Shomri team.
- Locked accounts are unlocked by an Admin.
- Exports respect the filters currently applied to the table.
- Notifications: Settings → Notifications changes the alert email and which alerts are sent.
- Billing, refunds and invoices are handled by the finance team, never by the assistant.
- Support hours are Monday to Friday, 8:00–18:00 East Africa Time.""",
        )
    ),
    prefix="/api/feedback",
)


# --- demo endpoints. Some fail on purpose so bug reports have real errors to show.
@app.get("/api/demo/orders/export")
async def export_orders():
    await asyncio.sleep(0.3 + random.random() * 0.3)
    return JSONResponse({"error": "Export worker timed out"}, status_code=500)


@app.get("/api/demo/inventory/sync")
async def sync_inventory():
    await asyncio.sleep(0.4)
    return JSONResponse({"error": "Warehouse API rejected the token"}, status_code=502)


@app.get("/api/health")
def health():
    return {"ok": True}
