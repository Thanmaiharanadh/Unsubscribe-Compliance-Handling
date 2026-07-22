# Unsubscribe & Compliance Handling System

A lightweight **FastAPI** service that demonstrates how to implement an
email unsubscribe / suppression workflow in line with **CAN-SPAM** and
**GDPR** principles — specifically, the requirement that opt-out requests
be honored **immediately** and that no further emails be sent to a user
once they withdraw consent.

---

## Overview

Email marketing systems are legally required to give recipients a simple,
reliable way to stop receiving emails. This project simulates that entire
lifecycle in a small, self-contained backend:

1. A user clicks an **unsubscribe link** embedded in an email.
2. The link hits a `GET /unsubscribe` endpoint.
3. The system validates the email, marks the user's `email_preference` as
   `False`, and adds them to a permanent **suppression list**.
4. A clean, professional **HTML confirmation page** is shown.
5. From that point on, the simulated email-sending pipeline will **refuse**
   to send that user any further emails — checked against both their
   preference flag and the suppression list as a safety net.

This project is intentionally built with **in-memory + JSON-file storage**
to keep it simple and dependency-free, while still mirroring the structure
you'd use in a real production system (just swap the storage layer for a
real database).

---

## Features

- ✅ `GET /unsubscribe?email=...` endpoint that immediately processes opt-outs
- ✅ Email format validation (rejects malformed addresses)
- ✅ Graceful handling of: invalid email, email not found, already unsubscribed
- ✅ Professional, styled HTML confirmation page
- ✅ Simulated user database (`users.json`) with `email_preference` flags
- ✅ Independent **suppression list** as a compliance safety net
- ✅ Simulated email-sending pipeline (`email_service.py`) that:
  - Skips sending to unsubscribed / opted-out users
  - Automatically appends a working unsubscribe link to every email
- ✅ `GET /status` utility endpoint for quick subscriber count checks
- ✅ Self-contained simulation test suite (`test_cases.py`)
- ✅ Clean, modular, fully commented code

---

## Project Structure

```
unsubscribe_compliance/
│
├── main.py               # FastAPI app, routes, validation, error handling
├── email_service.py      # Simulated email sending + compliance checks
├── suppression_list.py   # In-memory suppression list (opt-out registry)
├── test_cases.py         # Simulation test cases for all key behaviors
├── users.json            # Simulated user database (email -> preference)
├── README.md             # Project documentation (this file)
├── requirements.txt      # Python dependencies
└── .gitignore             # Files/folders excluded from version control
```

### File-by-file purpose

| File | Purpose |
|---|---|
| `main.py` | The FastAPI application itself. Defines the `/unsubscribe`, `/status`, and `/` routes, loads/saves `users.json`, validates email format, and renders the HTML confirmation pages. |
| `email_service.py` | Simulates an outbound email pipeline. Before "sending" any email, it checks the suppression list and the user's `email_preference` flag, and skips sending if either indicates an opt-out. Also builds the unsubscribe link added to every email. |
| `suppression_list.py` | A small class representing the authoritative record of who has unsubscribed. Kept separate from the user database so that opt-outs are never silently lost, even if user records change. |
| `test_cases.py` | Runs a series of simulation tests against the API and the email service to verify correct behavior (valid unsubscribe, duplicate unsubscribe, invalid email, missing user, email skipping, etc). |
| `users.json` | A simple simulated database: a JSON object mapping email addresses to their `email_preference` (`true` = subscribed, `false` = unsubscribed). |

---

## Installation

**Requirements:** Python 3.9+

```bash
# 1. Clone or download this project, then move into it
cd unsubscribe_compliance

# 2. (Recommended) create a virtual environment
python -m venv venv
source venv/bin/activate      # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

---

## Running the Application

```bash
python -m uvicorn main:app --reload
```

The app will be available at:

```
http://localhost:8000
```

Interactive API docs (Swagger UI) are automatically available at:

```
http://localhost:8000/docs
```

---

## API Endpoint

### `GET /unsubscribe`

Immediately unsubscribes a user from future emails.

**Query Parameters**

| Name | Type | Required | Description |
|---|---|---|---|
| `email` | string | Yes | The email address to unsubscribe |

**Responses**

| Scenario | Status Code | Result |
|---|---|---|
| Successful unsubscribe | `200` | HTML page: "You have successfully unsubscribed..." |
| Already unsubscribed | `200` | HTML page noting the user is already unsubscribed |
| Invalid email format | `400` | HTML error page explaining the email is invalid |
| Email not found in system | `404` | HTML error page explaining the email wasn't found |

### `GET /status`

Returns a quick JSON summary of subscriber counts (helpful for verification/demo purposes):

```json
{
  "total_users": 4,
  "suppressed_users": 1,
  "active_subscribers": 3
}
```

---

## Sample Requests

**Successful unsubscribe:**
```
GET http://localhost:8000/unsubscribe?email=john@example.com
```

**Already unsubscribed:**
```
GET http://localhost:8000/unsubscribe?email=mike@example.com
```
(`mike@example.com` starts with `email_preference: false` in `users.json`)

**Invalid email:**
```
GET http://localhost:8000/unsubscribe?email=not-an-email
```

**Email not found:**
```
GET http://localhost:8000/unsubscribe?email=doesnotexist@example.com
```

You can try these directly in a browser, with `curl`, or through the
Swagger UI at `/docs`.

```bash
curl "http://localhost:8000/unsubscribe?email=john@example.com"
```

---

## Testing

A simulation test suite is included in `test_cases.py`, built on FastAPI's
`TestClient`. It exercises:

- A successful unsubscribe flow
- Duplicate unsubscribe attempts
- Invalid email format handling
- Email-not-found handling
- The email service correctly skipping opted-out / unsubscribed users
- The email service correctly sending to subscribed users
- A full end-to-end flow: send → unsubscribe → attempt to send again
- Bulk email simulation across multiple recipients
- The `/status` endpoint reporting accurate counts

**Run the tests:**

```bash
python test_cases.py
```

Each test prints a clear `✅ PASS` or `❌ FAIL` line so results are easy to
scan during review or a live demo.

---

## Compliance Notes

- **CAN-SPAM**: Requires a clear, working opt-out mechanism in every
  commercial email, and that opt-out requests be honored promptly (within
  10 business days under the law; this system honors them **instantly**).
- **GDPR**: Requires that consent be as easy to withdraw as it was to give.
  A one-click unsubscribe link satisfies this principle directly.
- The **suppression list** exists specifically so that an opt-out is never
  lost even if a user's account record is deleted or recreated — sending
  logic should always check suppression status as a final safety net.

---

## Future Enhancements

- Replace `users.json` / in-memory storage with a real database (PostgreSQL, MongoDB, etc.)
- Add authentication/signing to unsubscribe links (e.g. signed tokens) to prevent abuse
- Add a "re-subscribe" / preference-center endpoint for granular opt-in management
- Persist the suppression list independently (e.g. Redis) so it survives restarts
- Add audit logging for all preference changes (who, when, from where)
- Send actual emails via a provider (SMTP, AWS SES, SendGrid) instead of simulating
- Add rate limiting to the `/unsubscribe` endpoint to prevent abuse
- Internationalize the confirmation page (multi-language support)
- Add a Docker setup for easy deployment

---

## License

This project was built as a learning/internship demonstration project and
is free to use, modify, and extend.
#   u n s u b s c r i b e - h a n d l i n g  
 