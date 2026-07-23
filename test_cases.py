"""
test_cases.py
-------------
Simulation test cases for the unsubscribe & compliance system.

These are written as simple, readable functions (rather than requiring a
pytest setup) so they can be run directly with:

    python test_cases.py

Each test prints a clear PASS/FAI]L line so the behavior is easy to verify
during a review or demo. For a more rigorous CI setup, these could be
converted to `assert`-based pytest functions using FastAPI's TestClient.
"""

import json
from pathlib import Path

from fastapi.testclient import TestClient
from urllib.parse import urlparse, parse_qs
import main  # imports the FastAPI app + in-memory users_db
from email_service import send_email, send_bulk_emails
from suppression_list import suppression_list

client = TestClient(main.app)

PASS = "✅ PASS"
FAIL = "❌ FAIL"


def reset_test_state():
    """
    Reset main.users_db and the suppression list to a known state before
    each test run, so tests don't interfere with one another.
    """
    main.users_db.clear()
    main.users_db.update(
        {
            "john@example.com": {"email_preference": True},
            "jane@example.com": {"email_preference": True},
            "mike@example.com": {"email_preference": False},
        }
    )
    suppression_list._suppressed.clear()


def test_valid_unsubscribe():
    """A subscribed user should be able to unsubscribe successfully."""
    reset_test_state()
    response = client.get("/unsubscribe", params={"email": "john@example.com"})
    success = (
        response.status_code == 200
        and "successfully unsubscribed" in response.text.lower()
        and main.users_db["john@example.com"]["email_preference"] is False
        and suppression_list.is_suppressed("john@example.com")
    )
    print(f"{PASS if success else FAIL} - test_valid_unsubscribe")


def test_already_unsubscribed():
    """Unsubscribing twice should be handled gracefully, not as an error."""
    reset_test_state()
    client.get("/unsubscribe", params={"email": "jane@example.com"})
    response = client.get("/unsubscribe", params={"email": "jane@example.com"})
    success = response.status_code == 200 and "already" in response.text.lower()
    print(f"{PASS if success else FAIL} - test_already_unsubscribed")


def test_invalid_email_format():
    """A malformed email should return a 400 error with a helpful message."""
    reset_test_state()
    response = client.get("/unsubscribe", params={"email": "not-an-email"})
    success = response.status_code == 400 and "invalid" in response.text.lower()
    print(f"{PASS if success else FAIL} - test_invalid_email_format")


def test_email_not_found():
    """An email that doesn't exist in the user database should return 404."""
    reset_test_state()
    response = client.get("/unsubscribe", params={"email": "unknown@example.com"})
    success = response.status_code == 404 and "not found" in response.text.lower()
    print(f"{PASS if success else FAIL} - test_email_not_found")


def test_email_skipped_for_unsubscribed_user():
    """send_email() must skip users who already opted out."""
    reset_test_state()
    result = send_email(
        "mike@example.com", "Weekly Newsletter", "Hello!", main.users_db
    )
    success = result["status"] == "skipped"
    print(f"{PASS if success else FAIL} - test_email_skipped_for_unsubscribed_user")


def test_email_sent_for_subscribed_user():
    """send_email() should send to users who are still subscribed."""
    reset_test_state()
    result = send_email(
        "john@example.com", "Weekly Newsletter", "Hello!", main.users_db
    )
    success = (
        result["status"] == "sent"
        and "unsubscribe?email=john%40example.com" in result["unsubscribe_link"]
    )
    print(f"{PASS if success else FAIL} - test_email_sent_for_subscribed_user")


def test_email_skipped_after_unsubscribe_via_endpoint():
    """
    Full end-to-end flow:
        1. Send an email to a subscribed user (should succeed).
        2. User clicks the unsubscribe link (hits the endpoint).
        3. Attempt to send another email -> should now be skipped.
    """
    reset_test_state()
    first_result = send_email("john@example.com", "Promo", "Big sale!", main.users_db)
    client.get("/unsubscribe", params={"email": "john@example.com"})
    second_result = send_email("john@example.com", "Promo 2", "Another sale!", main.users_db)

    success = first_result["status"] == "sent" and second_result["status"] == "skipped"
    print(f"{PASS if success else FAIL} - test_email_skipped_after_unsubscribe_via_endpoint")


def test_bulk_email_simulation():
    """send_bulk_emails() should correctly send to some and skip others."""
    reset_test_state()
    results = send_bulk_emails(
        ["john@example.com", "mike@example.com", "ghost@example.com"],
        "Bulk Campaign",
        "Check out our update!",
        main.users_db,
    )
    statuses = {r["email"]: r["status"] for r in results}
    success = (
        statuses["john@example.com"] == "sent"
        and statuses["mike@example.com"] == "skipped"
        and statuses["ghost@example.com"] == "skipped"
    )
    print(f"{PASS if success else FAIL} - test_bulk_email_simulation")


def test_status_endpoint():
    """The /status endpoint should report accurate subscriber counts."""
    reset_test_state()
    client.get("/unsubscribe", params={"email": "john@example.com"})
    response = client.get("/status")
    data = response.json()
    success = (
        response.status_code == 200
        and data["total_users"] == 3
        and data["suppressed_users"] == 1
    )
    print(f"{PASS if success else FAIL} - test_status_endpoint")


def test_xss_payload_is_escaped():
    """Ensure script tags are escaped in the invalid email response."""
    reset_test_state()

    payload = "<script>alert('xss')</script>"
    response = client.get("/unsubscribe", params={"email": payload})

    success = (
        response.status_code == 400
        and "<script>" not in response.text
        and "&lt;script&gt;" in response.text
    )

    print(f"{PASS if success else FAIL} - test_xss_payload_is_escaped")


def test_plus_email_round_trip():
    """Ensure '+' emails are URL encoded correctly."""

    from email_service import build_unsubscribe_link

    email = "user+promo@example.com"
    link = build_unsubscribe_link(email)

    parsed = parse_qs(urlparse(link).query)

    success = parsed["email"][0] == email

    print(f"{PASS if success else FAIL} - test_plus_email_round_trip")


def run_all_tests():
    print("\nRunning Unsubscribe & Compliance System Simulation Tests\n" + "-" * 60)
    test_valid_unsubscribe()
    test_already_unsubscribed()
    test_invalid_email_format()
    test_email_not_found()
    test_email_skipped_for_unsubscribed_user()
    test_email_sent_for_subscribed_user()
    test_email_skipped_after_unsubscribe_via_endpoint()
    test_bulk_email_simulation()
    test_status_endpoint()
    test_xss_payload_is_escaped()
    test_plus_email_round_trip()

    print("-" * 60 + "\nAll tests completed.\n")


if __name__ == "__main__":
    run_all_tests()
