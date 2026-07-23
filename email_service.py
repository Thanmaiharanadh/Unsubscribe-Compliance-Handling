"""
email_service.py
-----------------
Simulates an outbound email pipeline.

Key compliance rule implemented here:
    Before sending ANY marketing/notification email, the service MUST check
    the recipient's `email_preference` flag (and, as a second safety net,
    the suppression list). If the user has opted out, the email is skipped
    entirely — no exceptions.

Every simulated email also includes a one-click unsubscribe link, as
required by CAN-SPAM ("clear and conspicuous" opt-out mechanism) and best
practice under GDPR (easy withdrawal of consent).
"""

from suppression_list import suppression_list
from urllib.parse import quote

# Base URL of the running FastAPI app. In production this would come from
# an environment variable / settings object rather than being hardcoded.
BASE_URL = "http://localhost:8000"


def build_unsubscribe_link(email: str) -> str:
    """Construct the unsubscribe URL for a given recipient."""
    encoded_email = quote(email, safe="")
    return f"{BASE_URL}/unsubscribe?email={encoded_email}"


def send_email(email: str, subject: str, body: str, users_db: dict) -> dict:
    """
    Simulate sending an email to a single recipient.

    Compliance logic:
        1. If the recipient is on the suppression list -> skip.
        2. If the recipient's `email_preference` is False -> skip.
        3. Otherwise -> "send" the email (here, we just print/log it) with
           an unsubscribe link appended to the footer.

    Args:
        email: Recipient's email address.
        subject: Email subject line.
        body: Email body text.
        users_db: The in-memory "database" of users and their preferences.

    Returns:
        A dict describing the outcome, e.g.:
            {"email": "...", "status": "sent" | "skipped", "reason": "..."}
    """
    normalized_email = email.strip().lower()
    user_record = users_db.get(normalized_email)

    # --- Compliance Check 1: Suppression list (authoritative, fail-safe) ---
    if suppression_list.is_suppressed(normalized_email):
        return {
            "email": normalized_email,
            "status": "skipped",
            "reason": "Recipient is on the suppression list (unsubscribed).",
        }

    # --- Compliance Check 2: User does not exist in our system at all ----
    if user_record is None:
        return {
            "email": normalized_email,
            "status": "skipped",
            "reason": "Recipient not found in user database.",
        }

    # --- Compliance Check 3: Explicit preference flag ---------------------
    if not user_record.get("email_preference", False):
        return {
            "email": normalized_email,
            "status": "skipped",
            "reason": "User's email_preference is set to False.",
        }

    # --- All checks passed: simulate sending the email ---------------------
    unsubscribe_link = build_unsubscribe_link(normalized_email)
    full_body = (
        f"{body}\n\n"
        f"---\n"
        f"If you no longer wish to receive these emails, you can "
        f"unsubscribe at any time:\n{unsubscribe_link}"
    )

    # In a real system this is where you'd call an SMTP server / SES / etc.
    print(f"[EMAIL SENT] To: {normalized_email} | Subject: {subject}")
    print(full_body)
    print("-" * 60)

    return {
        "email": normalized_email,
        "status": "sent",
        "subject": subject,
        "unsubscribe_link": unsubscribe_link,
    }


def send_bulk_emails(emails: list, subject: str, body: str, users_db: dict) -> list:
    """
    Simulate sending an email campaign to multiple recipients.

    Returns a list of result dicts (one per recipient), so a caller can
    easily see who was sent an email vs. who was skipped and why.
    """
    results = []

    for email in emails:
        result = send_email(email, subject, body, users_db)
        results.append(result)

    return results
