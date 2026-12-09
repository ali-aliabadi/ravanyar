"""Catalog review stamps tied to the metadata an editor actually reviewed."""

import hashlib
import json
from dataclasses import asdict, dataclass, replace
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from core.errors import NotFoundError, WrongStateError
from core.models import Account, ResourceEditorialReview, Role
from core.resources import CATALOG, Resource, ResourceId
from core.verification import require_role


@dataclass(frozen=True)
class ReviewItem:
    resource: Resource
    catalog_fingerprint: str
    withdrawn_at: datetime | None


def _fingerprint(resource: Resource) -> str:
    metadata = asdict(resource)
    metadata.pop("editorial_reviewed_at")
    for optional_credit in ("original_author", "author_credit_url"):
        if metadata[optional_credit] is None:
            metadata.pop(optional_credit)
    encoded = json.dumps(metadata, ensure_ascii=False, sort_keys=True, default=str).encode()
    return hashlib.sha256(encoded).hexdigest()


def _items() -> list[ReviewItem]:
    reviews = ResourceEditorialReview.objects.in_bulk(CATALOG)
    items = []
    for identity, resource in CATALOG.items():
        review = reviews.get(identity)
        fingerprint = _fingerprint(resource)
        if review is not None and review.catalog_fingerprint == fingerprint:
            resource = replace(resource, editorial_reviewed_at=review.reviewed_at)
        items.append(ReviewItem(resource, fingerprint, review.withdrawn_at if review else None))
    return items


def catalog() -> list[Resource]:
    return [item.resource for item in _items() if item.withdrawn_at is None]


def published_resource(identity: str | None) -> Resource | None:
    if not identity:
        return None
    return next((item for item in catalog() if item.id == identity), None)


def require_published(identity: ResourceId) -> None:
    if ResourceEditorialReview.objects.filter(pk=identity, withdrawn_at__isnull=False).exists():
        raise WrongStateError


def reviews(admin: Account) -> list[ReviewItem]:
    require_role(admin, Role.ADMIN)
    return _items()


def _review_row(admin: Account, identity: ResourceId) -> ResourceEditorialReview:
    require_role(admin, Role.ADMIN)
    if not Account.objects.select_for_update().filter(pk=admin.pk, is_active=True).exists():
        raise NotFoundError
    row, _ = ResourceEditorialReview.objects.select_for_update().get_or_create(pk=identity)
    return row


@transaction.atomic
def mark_reviewed(
    admin: Account, identity: ResourceId, fingerprint: str, *, restore: bool = False
) -> None:
    row = _review_row(admin, identity)
    if fingerprint != _fingerprint(CATALOG[identity]):
        raise WrongStateError
    if row.withdrawn_at is not None and not restore:
        raise WrongStateError
    row.catalog_fingerprint = fingerprint
    row.reviewed_at = timezone.now()
    row.reviewed_by = admin
    row.withdrawn_at = None
    row.save(update_fields=["catalog_fingerprint", "reviewed_at", "reviewed_by", "withdrawn_at"])


@transaction.atomic
def withdraw(admin: Account, identity: ResourceId) -> None:
    row = _review_row(admin, identity)
    if row.withdrawn_at is not None:
        return
    row.withdrawn_at = timezone.now()
    row.reviewed_at = None
    row.reviewed_by = None
    row.save(update_fields=["withdrawn_at", "reviewed_at", "reviewed_by"])


def clear(admin: Account, identity: ResourceId) -> None:
    require_role(admin, Role.ADMIN)
    ResourceEditorialReview.objects.filter(pk=identity, withdrawn_at__isnull=True).update(
        reviewed_at=None,
        reviewed_by=None,
    )


def forget(account: Account) -> None:
    ResourceEditorialReview.objects.filter(reviewed_by=account).update(reviewed_by=None)
