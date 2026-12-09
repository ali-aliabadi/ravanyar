"""Close due LiveKit rooms as a small independent worker."""

import logging
import time
from typing import Any

from django.core.management.base import BaseCommand
from django.db import OperationalError, close_old_connections

from core import rooms

log = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Close LiveKit rooms at their deadline and retry incomplete closures."

    def handle(self, *args: Any, **options: Any) -> None:
        while True:
            close_old_connections()
            try:
                rooms.close_overdue()
            except OperationalError:
                log.warning("video room cleanup waiting for PostgreSQL")
            time.sleep(5)
