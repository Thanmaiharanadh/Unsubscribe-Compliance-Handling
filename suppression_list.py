"""
suppression_list.py
--------------------
Maintains the "suppression list" — the authoritative record of every email
address that has opted out of communications.

In a real production system this would be backed by a persistent data store
(e.g. PostgreSQL, Redis, or a dedicated compliance service) so that the
suppression list survives application restarts and can be shared across
multiple services. For this simulation we keep it as an in-memory set,
which is fast to check and easy to reason about.

Why a separate suppression list (instead of just trusting the user record)?
-----------------------------------------------------------------------------
CAN-SPAM and GDPR compliance generally requires that once a person opts out,
that fact is never lost — even if their account record is later deleted,
corrupted, or recreated. A dedicated suppression list acts as a permanent,
independent safety net: before ANY email is sent, the sending pipeline should
check the suppression list first, regardless of what the user record says.
"""

from datetime import datetime
from typing import Dict, Set


class SuppressionList:
    """
    Tracks unsubscribed email addresses along with the timestamp at which
    they opted out. Provides simple, defensive methods for adding and
    checking suppression status.
    """

    def __init__(self) -> None:
        # Using a dict (not just a set) so we also retain *when* the
        # unsubscribe happened — useful for audits and compliance reporting.
        self._suppressed: Dict[str, str] = {}

    def add(self, email: str) -> bool:
        """
        Add an email to the suppression list.

        Returns:
            True  -> email was newly added.
            False -> email was already present (i.e. already unsubscribed).
        """
        normalized = email.strip().lower()
        if normalized in self._suppressed:
            return False

        self._suppressed[normalized] = datetime.utcnow().isoformat()
        return True

    def is_suppressed(self, email: str) -> bool:
        """Check whether an email address is on the suppression list."""
        return email.strip().lower() in self._suppressed

    def get_suppressed_at(self, email: str) -> str:
        """Return the ISO timestamp at which the email was suppressed."""
        return self._suppressed.get(email.strip().lower(), "")

    def all_suppressed(self) -> Set[str]:
        """Return a copy of all suppressed email addresses (for auditing)."""
        return set(self._suppressed.keys())

    def count(self) -> int:
        """Return the total number of suppressed addresses."""
        return len(self._suppressed)

    def load_existing(self, emails):
        """
        Load already unsubscribed users into the suppression list
        when the application starts.
        """
        self._suppressed.clear()

        for email in emails:
            normalized = email.strip().lower()
            self._suppressed[normalized] = datetime.utcnow().isoformat()

    

# A single shared instance used across the application (simple singleton
# pattern). In a larger system this would likely be a database-backed
# repository injected via dependency injection instead.
suppression_list = SuppressionList()
