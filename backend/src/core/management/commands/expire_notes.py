"""Delete AI session notes nobody confirmed within 14 days: `manage.py expire_notes`
(SPEC-0005). The deploy runs it with the reminders, every 10 minutes."""

from typing import Any

from django.core.management.base import BaseCommand

from core import notes, referrals


class Command(BaseCommand):
    help = "Delete old unconfirmed notes and erase expired referral summaries."

    def handle(self, *args: Any, **options: Any) -> None:
        self.stdout.write(f"notes expired: {notes.expire()}")
        self.stdout.write(f"referrals expired: {referrals.expire()}")
