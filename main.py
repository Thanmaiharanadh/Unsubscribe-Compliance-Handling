"""
main.py
-------
The FastAPI application entry point.

Responsibilities:
    * Loads the simulated user database (users.json) into memory at startup.
    * Exposes the GET /unsubscribe endpoint, which is the core compliance
      feature of this project: it lets any recipient immediately opt out
      of future emails by visiting a single link.
    * Validates input, handles errors gracefully, and returns a clean,
      professional HTML confirmation page.

Run with:
    python -m uvicorn main:app --reload
"""

import json
import re
from pathlib import Path
import html

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

from suppression_list import suppression_list

# ---------------------------------------------------------------------------
# App initialization
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Unsubscribe & Compliance Handling System",
    description=(
        "A CAN-SPAM / GDPR compliant unsubscribe service that immediately "
        "honors opt-out requests."
    ),
    version="1.0.0",
)

USERS_FILE = Path(__file__).parent / "users.json"

# A simple, widely-used email validation regex. Not a full RFC 5322
# implementation, but sufficient for catching obviously malformed input.
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


# ---------------------------------------------------------------------------
# In-memory "database" of users
# ---------------------------------------------------------------------------
def load_users() -> dict:
    """Load the simulated user database from users.json into memory."""
    if not USERS_FILE.exists():
        return {}
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_users(users: dict) -> None:
    """
    Persist the in-memory user database back to users.json.

    In a real production system, this would instead be a write to a proper
    database (e.g. PostgreSQL/MySQL) with transactional guarantees. We write
    back to disk here purely to keep this simulation's "source of truth"
    file in sync with the in-memory state.
    """
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)


# Loaded once at startup; mutated in-memory as unsubscribes happen.
users_db: dict = load_users()

suppression_list.load_existing(
    [
        email
        for email, user in users_db.items()
        if not user.get("email_preference", True)
    ]
)
# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------
def is_valid_email(email: str) -> bool:
    """Return True if `email` matches a basic, sane email format."""
    return bool(EMAIL_REGEX.match(email.strip()))


def render_html_response(title: str, message: str, status_code: int = 200) -> HTMLResponse:
    """
    Render a clean, professional HTML page for unsubscribe responses
    (both success and error states), so users see a polished page rather
    than raw JSON in their browser.
    """
    title = html.escape(title)
    message = html.escape(message)
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>{title}</title>
        <style>
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif;
                background-color: #f4f6f8;
                display: flex;
                align-items: center;
                justify-content: center;
                height: 100vh;
                margin: 0;
            }}
            .card {{
                background: #ffffff;
                padding: 40px 48px;
                border-radius: 12px;
                box-shadow: 0 4px 18px rgba(0, 0, 0, 0.08);
                max-width: 480px;
                text-align: center;
            }}
            h1 {{
                color: #2c3e50;
                font-size: 22px;
                margin-bottom: 12px;
            }}
            p {{
                color: #5a6b7b;
                font-size: 15px;
                line-height: 1.5;
            }}
            .icon {{
                font-size: 40px;
                margin-bottom: 16px;
            }}
            .footer {{
                margin-top: 24px;
                font-size: 12px;
                color: #a0aab3;
            }}
        </style>
    </head>
    <body>
        <div class="card">
            <div class="icon">{"✅" if status_code == 200 else "⚠️"}</div>
            <h1>{title}</h1>
            <p>{message}</p>
            <div class="footer">This action was processed in accordance with CAN-SPAM and GDPR requirements.</div>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content, status_code=status_code)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
def root():
    """Simple landing page confirming the service is running."""
    return render_html_response(
        title="Unsubscribe & Compliance Service",
        message="This service is running. Use the /unsubscribe endpoint to process opt-out requests.",
    )


@app.get("/unsubscribe", response_class=HTMLResponse)
def unsubscribe(email: str = Query(..., description="Email address to unsubscribe")):
    """
    GET /unsubscribe?email=user@example.com

    Immediately honors an unsubscribe request:
        1. Validates the email format.
        2. Confirms the email exists in our user database.
        3. Checks whether the user has already unsubscribed.
        4. Sets email_preference -> False and adds the email to the
           suppression list.
        5. Returns a professional HTML confirmation page.
    """
    normalized_email = email.strip().lower()

    # --- 1. Validate email format -----------------------------------------
    if not is_valid_email(normalized_email):
        safe_email = email

        return render_html_response(
            title="Invalid Email Address",
            message=(
                f"'{safe_email}' does not appear to be a valid email address. "
                "Please check the link and try again."
            ),
            status_code=400,
        )

    # --- 2. Check the email exists in our system ---------------------------
    user_record = users_db.get(normalized_email)
    if user_record is None:
        return render_html_response(
            title="Email Not Found",
            message=(
                "We could not find this email address in our system. "
                "If you believe this is an error, please contact support."
            ),
            status_code=404,
        )

    # --- 3. Check if already unsubscribed -----------------------------------
    if suppression_list.is_suppressed(normalized_email) or not user_record.get(
        "email_preference", True
    ):
        return render_html_response(
            title="Already Unsubscribed",
            message=(
                "This email address has already been unsubscribed. "
                "You will not receive further emails from us."
            ),
            status_code=200,
        )

    # --- 4. Update preference + suppression list ----------------------------
    user_record["email_preference"] = False
    users_db[normalized_email] = user_record
    suppression_list.add(normalized_email)
    save_users(users_db)  # persist change to users.json

    # --- 5. Return success confirmation -------------------------------------
    return render_html_response(
        title="Unsubscribed Successfully",
        message="You have successfully unsubscribed. You will no longer receive our emails.",
        status_code=200,
    )


@app.get("/status")
def status():
    """
    Utility endpoint (not required by spec, but useful for verification):
    returns counts of total users vs. suppressed users.
    """
    return {
        "total_users": len(users_db),
        "suppressed_users": suppression_list.count(),
        "active_subscribers": sum(
            1 for u in users_db.values() if u.get("email_preference", False)
        ),
    }


# ---------------------------------------------------------------------------
# Friendly error handlers (so the API never returns an unstyled 500 page)
# ---------------------------------------------------------------------------
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": "Invalid request", "details": jsonable_encoder(exc.errors())},
    )
