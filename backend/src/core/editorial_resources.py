"""Catalog review stamps tied to the metadata an editor actually reviewed."""

import hashlib
import json
from dataclasses import asdict, dataclass, replace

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


def _fingerprint(resource: Resource) -> str:
    metadata = asdict(resource)
    metadata.pop("editorial_reviewed_at")
    encoded = json.dumps(metadata, ensure_ascii=False, sort_keys=True, default=str).encode()
    return hashlib.sha256(encoded).hexdigest()


def catalog() -> list[Resource]:
    reviews = ResourceEditorialReview.objects.in_bulk(CATALOG)
    items = []
    for identity, resource in CATALOG.items():
        review = reviews.get(identity)
        if review is not None and review.catalog_fingerprint == _fingerprint(resource):
            resource = replace(resource, editorial_reviewed_at=review.reviewed_at)
        items.append(resource)
    return items


def reviews(admin: Account) -> list[ReviewItem]:
    require_role(admin, Role.ADMIN)
    return [ReviewItem(resource, _fingerprint(resource)) for resource in catalog()]


@transaction.atomic
def mark_reviewed(admin: Account, identity: ResourceId, fingerprint: str) -> None:
    require_role(admin, Role.ADMIN)
    if not Account.objects.select_for_update().filter(pk=admin.pk, is_active=True).exists():
        raise NotFoundError
    if fingerprint != _fingerprint(CATALOG[identity]):
        raise WrongStateError
    ResourceEditorialReview.objects.update_or_create(
        pk=identity,
        defaults={
            "catalog_fingerprint": fingerprint,
            "reviewed_at": timezone.now(),
            "reviewed_by": admin,
        },
    )


def clear(admin: Account, identity: ResourceId) -> None:
    require_role(admin, Role.ADMIN)
    ResourceEditorialReview.objects.filter(pk=identity).delete()


def forget(account: Account) -> None:
    ResourceEditorialReview.objects.filter(reviewed_by=account).update(reviewed_by=None)
