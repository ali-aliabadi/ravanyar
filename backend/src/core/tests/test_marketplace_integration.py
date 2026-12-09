from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import AccessLog, Account, CatalogProduct, Purpose
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"
ADMIN = "/api/admin/marketplace"
PUBLIC = "/api/marketplace"


def test_shopper_controls_private_sponsored_topic(sign_in: Callable[..., str]) -> None:
    phone = make_phone(1860)
    buyer = sign_in(phone)
    other = sign_in(make_phone(1861))
    therapist = sign_in(make_phone(1862), role="therapist")
    app = Client()
    path = "/api/me/marketplace-sponsored-topic"

    def set_topic(actor: str, value: str) -> int:
        return app.put(path, {"sponsor_topic": value}, JSON, **bearer(actor)).status_code

    assert get(path, buyer).json() == {"sponsor_topic": ""}
    assert get(path, therapist).status_code == 403
    assert set_topic(therapist, "parenting") == 403
    assert set_topic(buyer, "invalid") == 422
    assert set_topic(buyer, "parenting") == 204
    saved = get(path, buyer)
    assert saved["Cache-Control"] == "no-store"
    assert saved.json() == {"sponsor_topic": "parenting"}
    assert get(path, other).json() == {"sponsor_topic": ""}
    account = Account.objects.get(phone_index=blind_index(phone))
    assert account.marketplace_sponsor_topic_ct is not None
    assert b"parenting" not in account.marketplace_sponsor_topic_ct
    assert AccessLog.objects.filter(
        actor=account, subject=account, purpose=Purpose.MARKETPLACE_PREFERENCES
    ).exists()
    assert set_topic(buyer, "") == 204
    account.refresh_from_db()
    assert account.marketplace_sponsor_topic_ct is None
    assert set_topic(buyer, "education") == 204
    assert app.delete("/api/me", **bearer(buyer)).status_code == 204
    account.refresh_from_db()
    assert account.marketplace_sponsor_topic_ct is None and account.wrapped_key is None


def test_marketplace_catalog_requires_publication_and_labels_sponsorship(
    sign_in: Callable[..., str],
) -> None:
    admin = sign_in(make_phone(622))
    Account.objects.filter(phone_index=blind_index(make_phone(622))).update(role="admin")
    client = sign_in(make_phone(623))
    fields = {
        "title": "کتاب نمونه",
        "description": "معرفی محصول نمونه",
        "seller_name": "ناشر نمونه",
        "kind": "book",
        "price_rial": 200000,
        "sponsored": True,
    }
    assert post(ADMIN, client, fields).status_code == 403
    assert get(ADMIN, client).status_code == 403
    assert post(ADMIN, admin, fields | {"price_rial": -1}).status_code == 422
    unsponsored_tag = fields | {"sponsored": False, "sponsor_topic": "parenting"}
    assert post(ADMIN, admin, unsponsored_tag).status_code == 422
    assert post(ADMIN, admin, fields | {"sponsor_topic": "unlisted"}).status_code == 422
    response = post(ADMIN, admin, fields | {"sponsor_topic": "parenting"})
    assert response.status_code == 201
    identity = response.json()["id"]
    publish = f"{ADMIN}/{identity}/publish"
    assert get(PUBLIC, client).json()["count"] == 0
    assert get(f"{PUBLIC}?sponsored=true", client).json()["items"] == []
    assert post(publish, client).status_code == 403
    assert post(publish, admin).status_code == 204
    (default,) = get(PUBLIC, client).json()["items"]
    assert default == fields | {
        "id": identity,
        "quality_reviewed_at": None,
        "seller_profile_id": None,
    }
    assert get(f"{PUBLIC}?kind=course", client).json()["items"] == []
    assert get(f"{PUBLIC}?kind=book", client).json()["count"] == 1
    assert get(f"{PUBLIC}?sponsored=false", client).json()["items"] == []
    assert get(f"{PUBLIC}?kind=book&sponsored=true", client).json()["items"] == [default]
    parenting = get(f"{PUBLIC}?kind=book&sponsored=true&sponsor_topic=parenting", client)
    assert parenting.json()["items"] == [default]
    assert get(f"{PUBLIC}?sponsored=true&sponsor_topic=communication", client).json()["items"] == []
    assert get(f"{PUBLIC}?kind=course&sponsored=true", client).json()["items"] == []
    app = Client()
    assert app.delete(publish, **bearer(admin)).status_code == 204
    assert get(PUBLIC, client).json()["items"] == []
    assert (
        app.put(
            f"{ADMIN}/{identity}", fields | {"sponsored": False}, JSON, **bearer(admin)
        ).status_code
        == 204
    )
    assert post(publish, admin).status_code == 204
    assert get(PUBLIC, client).json()["items"][0]["sponsored"] is False
    assert get(f"{PUBLIC}?sponsored=true", client).json()["items"] == []
    assert get(f"{PUBLIC}?sponsored=false", client).json()["count"] == 1
    assert get(f"{PUBLIC}?sponsor_topic=parenting", client).json()["items"] == []


def test_quality_review_is_independent_of_sponsorship_and_bound_to_details(
    sign_in: Callable[..., str],
) -> None:
    admin = sign_in(make_phone(939))
    Account.objects.filter(phone_index=blind_index(make_phone(939))).update(role="admin")
    client = sign_in(make_phone(940))
    fields = {
        "title": "کتاب نمونه",
        "description": "معرفی محصول نمونه",
        "seller_name": "ناشر نمونه",
        "kind": "book",
        "sponsored": True,
    }
    identity = post(ADMIN, admin, fields).json()["id"]
    item = f"{ADMIN}/{identity}"
    publish = f"{item}/publish"
    app = Client()

    def mark(token: str, revision: str, reviewed: bool) -> int:
        return app.put(
            f"{item}/quality-review",
            {"revision": revision, "reviewed": reviewed},
            JSON,
            **bearer(token),
        ).status_code

    (draft,) = get(ADMIN, admin).json()["items"]
    revision = draft["quality_review_revision"]
    permit = f"{item}/sale-permission"
    evidence = {
        "revision": revision,
        "basis": "publisher_terms",
        "source": "https://example.test/terms",
    }
    assert app.put(permit, evidence, JSON, **bearer(client)).status_code == 403
    insecure = evidence | {"source": "http://example.test/terms"}
    assert app.put(permit, insecure, JSON, **bearer(admin)).status_code == 422
    assert app.put(permit, evidence, JSON, **bearer(admin)).status_code == 204
    (with_permission,) = get(ADMIN, admin).json()["items"]
    assert with_permission["sale_permission_reviewed_at"]
    assert with_permission["sale_permission_basis"] == evidence["basis"]
    assert with_permission["sale_permission_source"] == evidence["source"]
    assert with_permission["quality_reviewed_at"] is None
    assert mark(client, revision, True) == 403
    assert mark(admin, revision, True) == 204
    assert get(PUBLIC, client).json()["count"] == 0
    assert post(publish, admin).status_code == 204
    (public,) = get(PUBLIC, client).json()["items"]
    assert public["quality_reviewed_at"] and public["sponsored"] is True
    assert "quality_review_revision" not in public
    assert "sale_permission_source" not in public
    assert mark(admin, revision, True) == 204
    assert get(PUBLIC, client).json()["items"][0] == public

    assert app.delete(publish, **bearer(admin)).status_code == 204
    assert app.put(item, fields, JSON, **bearer(admin)).status_code == 204
    (unchanged,) = get(ADMIN, admin).json()["items"]
    assert unchanged["quality_reviewed_at"] == public["quality_reviewed_at"]
    assert app.put(item, fields | {"price_rial": 20000}, JSON, **bearer(admin)).status_code == 204
    (edited,) = get(ADMIN, admin).json()["items"]
    assert edited["quality_reviewed_at"] is None
    assert edited["sale_permission_reviewed_at"] is None
    assert app.put(permit, evidence, JSON, **bearer(admin)).status_code == 409
    assert mark(admin, revision, True) == 409
    new_revision = edited["quality_review_revision"]
    assert mark(admin, new_revision, True) == 204
    assert post(publish, admin).status_code == 204
    assert mark(admin, new_revision, False) == 204
    assert get(PUBLIC, client).json()["items"][0]["quality_reviewed_at"] is None


def test_service_directory_requires_a_safe_provider_link(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(632))
    Account.objects.filter(phone_index=blind_index(make_phone(632))).update(role="admin")
    client = sign_in(make_phone(633))
    directory = "/api/professional-services"
    details = {
        "title": "خدمت ساختگی خانواده",
        "description": "معرفی نمونهٔ خدمات",
        "seller_name": "مرکز نمونه",
        "kind": "family",
    }
    for invalid in (
        None,
        "http://example.test/",
        "https://name@example.test/",
        "javascript:alert(1)",
    ):
        rejected = post(ADMIN, admin, details | {"provider_url": invalid})
        assert rejected.status_code == 422
    payload = details | {"provider_url": "https://example.test/family"}
    created = post(ADMIN, admin, payload)
    assert created.status_code == 201
    identity = created.json()["id"]
    assert get(directory, client).json()["count"] == 0
    assert post(f"{ADMIN}/{identity}/publish", admin).status_code == 204
    assert get(PUBLIC, client).json()["count"] == 0
    assert get(f"{directory}?kind=financial", client).json()["count"] == 0
    (actual,) = get(f"{directory}?kind=family", client).json()["items"]
    assert actual["provider_url"] == "https://example.test/family"
    assert actual["title"] == details["title"]
    assert "client" not in actual
    assert "quality_reviewed_at" not in actual
    assert (
        Client()
        .put(
            f"{ADMIN}/{identity}/quality-review",
            {"revision": "0" * 64, "reviewed": True},
            JSON,
            **bearer(admin),
        )
        .status_code
        == 404
    )


def test_service_review_requires_a_current_listing_and_an_administrator(
    sign_in: Callable[..., str],
) -> None:
    admin = sign_in(make_phone(773))
    Account.objects.filter(phone_index=blind_index(make_phone(773))).update(role="admin")
    client = sign_in(make_phone(774))
    common = {"title": "خدمت نمونه", "description": "معرفی نمونه", "seller_name": "مرکز نمونه"}
    details = common | {"kind": "family", "provider_url": "https://example.test/service"}
    identity = post(ADMIN, admin, details).json()["id"]
    item = f"{ADMIN}/{identity}"
    review = f"{item}/provider-review"
    public = "/api/professional-services"
    app = Client()

    def mark(token: str, revision: str, source: str | None) -> int:
        return app.put(
            review, {"revision": revision, "source": source}, JSON, **bearer(token)
        ).status_code

    (draft,) = get(ADMIN, admin).json()["items"]
    key = draft["provider_review_revision"]
    assert key and draft["provider_reviewed_at"] is None
    assert mark(client, key, "registry") == 403
    assert mark(admin, key, "unknown") == 422
    assert mark(admin, key, "registry") == 204
    assert post(f"{item}/publish", admin).status_code == 204
    (listing,) = get(public, client).json()["items"]
    assert listing["provider_reviewed_at"]
    assert "provider_review_source" not in listing and "provider_review_revision" not in listing
    assert app.delete(f"{item}/publish", **bearer(admin)).status_code == 204
    assert app.put(item, details, JSON, **bearer(admin)).status_code == 204
    assert get(ADMIN, admin).json()["items"][0]["provider_review_source"] == "registry"
    assert (
        app.put(
            item, details | {"description": "اطلاعات بازبینی‌شده"}, JSON, **bearer(admin)
        ).status_code
        == 204
    )
    (newer,) = get(ADMIN, admin).json()["items"]
    assert newer["provider_reviewed_at"] is None and newer["provider_review_revision"] != key
    assert mark(admin, key, "registry") == 409
    new_key = newer["provider_review_revision"]
    assert mark(admin, new_key, "website") == 204
    assert mark(admin, new_key, None) == 204
    assert get(ADMIN, admin).json()["items"][0]["provider_reviewed_at"] is None
    book = post(ADMIN, admin, common | {"kind": "book"}).json()["id"]
    assert (
        app.put(
            f"{ADMIN}/{book}/provider-review",
            {"revision": key, "source": "website"},
            JSON,
            **bearer(admin),
        ).status_code
        == 404
    )


def test_provider_reports_are_private_and_resolved_with_the_listing(
    sign_in: Callable[..., str],
) -> None:
    admin = sign_in(make_phone(775))
    Account.objects.filter(phone_index=blind_index(make_phone(775))).update(role="admin")
    client = sign_in(make_phone(776))
    second = sign_in(make_phone(777))
    details = {
        "title": "خدمت نمونه",
        "description": "معرفی نمونه",
        "seller_name": "مرکز نمونه",
        "kind": "family",
        "provider_url": "https://example.test/service",
    }
    identity = post(ADMIN, admin, details).json()["id"]
    item = f"{ADMIN}/{identity}"
    public = "/api/professional-services"
    report = f"{public}/{identity}/report"
    clear = f"{item}/provider-reports"
    queue = f"{ADMIN}?reports_only=true"
    app = Client()
    assert get(report, client).status_code == 404
    assert post(f"{item}/publish", admin).status_code == 204
    assert Client().get(report).status_code == 401
    assert get(report, admin).status_code == 403
    state = get(report, client)
    assert state["Cache-Control"] == "no-store"
    revision = state.json()["revision"]

    def flag(actor: str, version: str, enabled: bool = True) -> int:
        return app.put(
            report, {"revision": version, "flagged": enabled}, JSON, **bearer(actor)
        ).status_code

    assert flag(client, revision) == 204
    assert flag(client, revision) == 204
    assert get(report, client).json()["flagged"] is True
    assert get(report, second).json()["flagged"] is False
    assert "provider_report_count" not in get(public, second).json()["items"][0]
    (queued,) = get(queue, admin).json()["items"]
    assert queued["id"] == identity and queued["provider_report_count"] == 1
    assert app.delete(clear, {"revision": revision}, JSON, **bearer(client)).status_code == 403
    assert flag(second, revision) == 204
    assert app.delete("/api/me", **bearer(second)).status_code == 204
    assert get(queue, admin).json()["items"][0]["provider_report_count"] == 1
    assert flag(client, revision, enabled=False) == 204
    assert get(queue, admin).json()["items"] == []
    assert flag(client, revision) == 204
    assert app.delete(f"{item}/publish", **bearer(admin)).status_code == 204
    assert (
        app.put(item, details | {"description": "اطلاعات تازه"}, JSON, **bearer(admin)).status_code
        == 204
    )
    assert post(f"{item}/publish", admin).status_code == 204
    assert flag(client, revision) == 409
    assert get(queue, admin).json()["items"] == []
    current = get(report, client).json()["revision"]
    assert flag(client, current) == 204
    assert app.delete(clear, {"revision": revision}, JSON, **bearer(admin)).status_code == 409
    assert app.delete(clear, {"revision": current}, JSON, **bearer(admin)).status_code == 204
    assert get(report, client).json()["flagged"] is False


def test_credential_check_is_separate_from_listing_review(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(783))
    reviewer = Account.objects.get(phone_index=blind_index(make_phone(783)))
    Account.objects.filter(pk=reviewer.pk).update(role="admin")
    client = sign_in(make_phone(784))
    fields = {
        "title": "خدمت حقوقی نمونه",
        "description": "معرفی نمونه",
        "seller_name": "ارائه‌دهنده نمونه",
        "kind": "legal",
        "provider_url": "https://example.test/legal",
    }
    identity = post(ADMIN, admin, fields).json()["id"]
    path = f"{ADMIN}/{identity}"
    action = f"{path}/provider-credential-check"
    revision = get(ADMIN, admin).json()["items"][0]["provider_review_revision"]
    publish = f"{path}/publish"
    assert post(publish, admin).status_code == 204
    catalogue = "/api/professional-services"
    assert get(catalogue, client).json()["items"][0]["provider_credential_checked_at"] is None
    app = Client()
    allowed = {"revision": revision, "checked": True}
    assert app.put(action, allowed, JSON, **bearer(client)).status_code == 403
    assert (
        app.put(action, allowed | {"revision": "0" * 64}, JSON, **bearer(admin)).status_code == 409
    )
    assert app.put(action, allowed, JSON, **bearer(admin)).status_code == 204
    row = CatalogProduct.objects.get(pk=identity)
    assert row.provider_credential_checked_by_id == reviewer.pk
    assert row.provider_reviewed_at is None and row.quality_reviewed_at is None
    assert app.put(action, allowed, JSON, **bearer(admin)).status_code == 204
    public = get(catalogue, client).json()["items"][0]
    assert public["provider_credential_checked_at"] and public["provider_reviewed_at"] is None
    assert "provider_credential_checked_by" not in public
    assert app.put(action, allowed | {"checked": False}, JSON, **bearer(admin)).status_code == 204
    assert get(catalogue, client).json()["items"][0]["provider_credential_checked_at"] is None
    assert app.put(action, allowed, JSON, **bearer(admin)).status_code == 204
    assert app.delete(publish, **bearer(admin)).status_code == 204
    updated = fields | {"provider_url": "https://example.test/changed"}
    assert app.put(path, updated, JSON, **bearer(admin)).status_code == 204
    assert app.put(action, allowed, JSON, **bearer(admin)).status_code == 409
    assert post(publish, admin).status_code == 204
    row.refresh_from_db()
    assert row.provider_credential_checked_by_id is None
    assert get(catalogue, client).json()["items"][0]["provider_credential_checked_at"] is None


def test_service_formats_filter_published_listings(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(780))
    Account.objects.filter(phone_index=blind_index(make_phone(780))).update(role="admin")
    directory = "/api/professional-services"
    details = {
        "title": "خدمت ساختگی",
        "description": "توضیحات نمونه",
        "seller_name": "مرکز نمونه",
        "kind": "family",
        "provider_url": "https://example.test/",
    }
    client = sign_in(make_phone(781))
    identities = {}
    for mode in ("", "online", "in_person", "both"):
        result = post(
            ADMIN, admin, details | {"service_mode": mode, "service_area": "  محدوده نمونه  "}
        )
        assert result.status_code == 201
        identities[mode] = result.json()["id"]
        assert post(f"{ADMIN}/{identities[mode]}/publish", admin).status_code == 204
    assert post(ADMIN, admin, details | {"service_mode": "email"}).status_code == 422
    assert (
        post(
            ADMIN, admin, details | {"kind": "book", "provider_url": None, "service_mode": "online"}
        ).status_code
        == 422
    )
    assert get(directory, client).json()["count"] == 4
    assert get(f"{directory}?mode=both", client).status_code == 422
    for mode in ("online", "in_person"):
        matches = get(f"{directory}?kind=family&mode={mode}", client).json()["items"]
        assert {item["id"] for item in matches} == {identities[mode], identities["both"]}
        assert all(item["service_area"] == "محدوده نمونه" for item in matches)
    item = next(
        item for item in get(ADMIN, admin).json()["items"] if item["id"] == identities["online"]
    )
    path = f"{ADMIN}/{item['id']}"
    http = Client()
    mark = {"source": "website", "revision": item["provider_review_revision"]}
    assert http.put(f"{path}/provider-review", mark, JSON, **bearer(admin)).status_code == 204
    assert http.delete(f"{path}/publish", **bearer(admin)).status_code == 204
    assert (
        http.put(path, details | {"service_mode": "both"}, JSON, **bearer(admin)).status_code == 204
    )
    assert http.put(f"{path}/provider-review", mark, JSON, **bearer(admin)).status_code == 409
    assert post(f"{path}/publish", admin).status_code == 204
    updated = next(
        item
        for item in get(directory, client).json()["items"]
        if item["id"] == identities["online"]
    )
    assert updated["provider_reviewed_at"] is None


def test_provider_directory_lists_and_filters_only_published_service_areas(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(782)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    client = sign_in(make_phone(783))
    directory = "/api/professional-services"
    app = Client()
    details = {
        "title": "خدمت ساختگی",
        "description": "توضیح ساختگی",
        "seller_name": "ارائه‌دهندهٔ نمونه",
        "provider_url": "https://example.test/",
    }
    listed: dict[str, str] = {}
    for kind, mode, area, published in (
        ("family", "both", "ناحیهٔ الف", True),
        ("legal", "online", "ناحیهٔ الف", True),
        ("family", "in_person", "ناحیهٔ ب", True),
        ("family", "online", "ناحیهٔ پیش‌نویس", False),
        ("family", "online", "", True),
    ):
        payload = details | {"kind": kind, "service_mode": mode, "service_area": area}
        identity = post(ADMIN, admin, payload).json()["id"]
        if published:
            assert post(f"{ADMIN}/{identity}/publish", admin).status_code == 204
        listed[mode] = identity
    areas = f"{directory}/areas"
    assert app.get(areas).status_code == 401
    assert set(get(areas, client).json()) == {"ناحیهٔ الف", "ناحیهٔ ب"}
    filters = {"kind": "family", "mode": "online", "area": "ناحیهٔ الف"}
    matches = app.get(directory, filters, **bearer(client))
    assert matches.status_code == 200 and matches["Cache-Control"] == "no-store"
    assert [item["id"] for item in matches.json()["items"]] == [listed["both"]]
    assert app.get(directory, {"area": "ناحیهٔ پیش‌نویس"}, **bearer(client)).json()["count"] == 0
    assert app.get(directory, {"area": "x" * 101}, **bearer(client)).status_code == 422
    assert app.delete(f"{ADMIN}/{listed['in_person']}/publish", **bearer(admin)).status_code == 204
    assert get(areas, client).json() == ["ناحیهٔ الف"]
