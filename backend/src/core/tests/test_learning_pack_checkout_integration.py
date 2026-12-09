from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from core import zarinpal
from core.crypto import blind_index
from core.models import (
    AccessLog,
    Account,
    Decision,
    LearningPack,
    LearningPackPurchase,
    Purpose,
    Role,
)
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
ADMIN = "/api/admin/learning-packs"
PURCHASES = "/api/me/learning-pack-purchases"
REVIEW = "/api/admin/learning-pack-payment-reviews"
MERCHANT = "00000000-0000-0000-0000-000000000107"
RETURN = "https://ravanyar.example/"
AUTHORITY = "S" + "r" * 35
REFERENCE = "670123"
PRICE = 250000
LESSON = "این متن ساختگی نسخهٔ نخست است."
WORKSHEET = "کاربرگ ساختگی نسخهٔ نخست"


def offer(sign_in: Callable[..., str]) -> tuple[str, str, str, str, dict[str, object]]:
    admin_phone = make_phone(865)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    client, other = (sign_in(make_phone(number)) for number in (866, 867))
    draft: dict[str, object] = {
        "rights_basis": "original",
        "title": "بستهٔ آزمایشی",
        "description": "معرفی ساختگی",
        "instructor": "مدرس نمونه",
        "outline": "سرفصل نمونه",
        "lesson_text": LESSON,
        "worksheet_text": WORKSHEET,
        "price_rial": PRICE,
        "paid_access_days": 4,
    }
    identity = post(ADMIN, admin, draft).json()["id"]
    assert post(f"{ADMIN}/{identity}/publish", admin).status_code == 204
    return admin, client, other, identity, draft


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_pending_pack_resume_preserves_the_accepted_quote_and_authority(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin, client, other, pack, _ = offer(sign_in)
    requests: list[tuple[int, str]] = []

    def request(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        assert mode == zarinpal.Mode.SANDBOX
        requests.append((amount, callback))
        return AUTHORITY

    monkeypatch.setattr("core.zarinpal.request_payment", request)
    base = {"pack_id": pack, "edition": 1}
    stale = post(PURCHASES, client, base | {"expected_amount": PRICE + 1000})
    assert stale.status_code == 409 and stale.json()["detail"] == "payment_amount_changed"
    assert requests == [] and not LearningPackPurchase.objects.exists()
    result = post(PURCHASES, client, base | {"expected_amount": PRICE})
    assert result.status_code == 201
    payment = result.json()
    path = f"{PURCHASES}/{payment['id']}"
    receipt = get(path, client)
    assert receipt.json()["can_resume"] is True
    assert "payment_url" not in receipt.json() and AUTHORITY not in receipt.content.decode()
    assert post(f"{path}/resume", other).status_code == 404
    reopened = post(f"{path}/resume", client)
    assert reopened.status_code == 200 and reopened["Cache-Control"] == "no-store"
    assert reopened.json() == payment and len(requests) == 1
    with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID=""):
        assert post(f"{path}/resume", client).status_code == 409
        assert "can_resume" not in get(path, client).json()
    order = LearningPackPurchase.objects.filter(pk=payment["id"])
    order.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert post(f"{path}/resume", client).status_code == 409
    assert "can_resume" not in get(path, client).json()
    order.update(expires_at=timezone.now() + timedelta(minutes=1))
    assert Client().delete(f"{ADMIN}/{pack}/publish", **bearer(admin)).status_code == 204
    assert post(f"{path}/resume", client).status_code == 409
    assert "can_resume" not in get(path, client).json()
    assert len(requests) == 1


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_completion_tracks_only_the_buyers_purchased_lesson(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, client, other, pack, _ = offer(sign_in)
    monkeypatch.setattr(zarinpal, "request_payment", lambda amount, callback, *, mode: AUTHORITY)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda amount, authority, *, mode: REFERENCE)
    identity = post(PURCHASES, client, {"pack_id": pack, "edition": 1}).json()["id"]
    path = f"{PURCHASES}/{identity}"
    action = f"{path}/completion"
    app = Client()
    payload = {"complete": True}
    assert app.put(action, payload, "application/json", **bearer(client)).status_code == 409
    assert post(f"{path}/verify", client).json()["status"] == "granted"
    assert app.put(action, payload, "application/json", **bearer(other)).status_code == 404
    completed = app.put(action, payload, "application/json", **bearer(client))
    assert completed.status_code == 200 and completed["Cache-Control"] == "no-store"
    first = completed.json()["completed_at"]
    assert first and get(path, client).json()["completed_at"] == first
    assert get(f"{path}/lesson", client).json()["completed_at"] == first
    end = LearningPackPurchase.objects.get(pk=identity).access_until
    assert end is not None
    monkeypatch.setattr(timezone, "now", lambda: end)
    assert get(f"{path}/lesson", client).status_code == 404
    assert (
        app.put(action, payload, "application/json", **bearer(client)).json()["completed_at"]
        == first
    )
    cleared = app.put(action, {"complete": False}, "application/json", **bearer(client))
    assert cleared.json() == {"completed_at": None}
    assert "completed_at" not in get(path, client).json()
    assert app.put(action, payload, "application/json", **bearer(client)).status_code == 409


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_verified_checkout_unlocks_only_the_original_edition_for_the_buyer(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin, client, other, pack, draft = offer(sign_in)
    requests: list[tuple[int, str]] = []
    checks: list[tuple[int, str]] = []

    def request(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        assert mode == zarinpal.Mode.SANDBOX
        requests.append((amount, callback))
        return AUTHORITY

    def verify(amount: int, authority: str, *, mode: zarinpal.Mode) -> str | None:
        assert mode == zarinpal.Mode.SANDBOX
        checks.append((amount, authority))
        return REFERENCE if len(checks) > 1 else None

    monkeypatch.setattr("core.zarinpal.request_payment", request)
    monkeypatch.setattr("core.zarinpal.verify_payment", verify)
    with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID=""):
        assert (
            get("/api/learning-packs", client).json()["items"][0]["sandbox_checkout_available"]
            is False
        )
        assert post(PURCHASES, client, {"pack_id": pack, "edition": 1}).status_code == 409
    assert (
        get("/api/learning-packs", client).json()["items"][0]["sandbox_checkout_available"] is True
    )
    assert "worksheet_text" not in get("/api/learning-packs", client).json()["items"][0]
    assert post(PURCHASES, client, {"pack_id": pack, "edition": 2}).status_code == 409
    response = post(PURCHASES, client, {"pack_id": pack, "edition": 1, "amount": 1})
    assert response.status_code == 201 and response["Cache-Control"] == "no-store"
    intent = response.json()
    assert intent["amount"] == PRICE
    identity = intent["id"]
    assert requests == [(PRICE, f"{RETURN}?learning_checkout={identity}")]
    assert post(PURCHASES, client, {"pack_id": pack, "edition": 1}).json() == intent
    path = f"{PURCHASES}/{identity}"
    assert get(path, other).status_code == 404
    assert post(f"{path}/verify", other).status_code == 404
    assert get(f"{path}/lesson", client).status_code == 404
    assert post(f"{path}/verify", client, {"reference": "invented"}).json()["status"] == "pending"
    assert get(f"{path}/lesson", client).status_code == 404
    verified = post(f"{path}/verify", client).json()
    assert verified["status"] == "granted" and verified["reference"] == REFERENCE
    assert post(f"{path}/verify", client).json() == verified
    assert post(PURCHASES, client, {"pack_id": pack, "edition": 1}).status_code == 409
    assert checks == [(PRICE, AUTHORITY), (PRICE, AUTHORITY)]
    assert get(PURCHASES, other).json()["items"] == []
    row = LearningPackPurchase.objects.get(pk=identity)
    assert pack.encode() not in bytes(row.offer_ct)
    assert row.reference_ct is not None and REFERENCE.encode() not in bytes(row.reference_ct)
    assert LESSON not in get(path, client).content.decode()
    assert "worksheet_text" not in get(path, client).json()
    assert post(f"{REVIEW}/{identity}", admin).status_code == 404
    assert get(f"{path}/lesson", client).json()["text"] == LESSON
    assert get(f"{path}/lesson", client).json()["worksheet_text"] == WORKSHEET
    assert get(f"{path}/lesson", other).status_code == 404

    editorial = f"{ADMIN}/{pack}"
    app = Client()
    assert app.delete(f"{editorial}/publish", **bearer(admin)).status_code == 204
    assert (
        app.put(
            editorial,
            draft | {"lesson_text": "نسخهٔ ساختگی دوم", "worksheet_text": "کاربرگ ساختگی دوم"},
            "application/json",
            **bearer(admin),
        ).status_code
        == 204
    )
    assert post(f"{editorial}/publish", admin).status_code == 204
    assert get(f"{path}/lesson", client).json()["text"] == LESSON
    assert get(f"{path}/lesson", client).json()["worksheet_text"] == WORKSHEET
    end = row.access_until
    assert end is not None
    assert row.verified_at is not None and end == row.verified_at + timedelta(days=4)
    monkeypatch.setattr(timezone, "now", lambda: end)
    assert get(f"{path}/lesson", client).status_code == 404
    assert get(path, client).json()["reference"] == REFERENCE
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not LearningPackPurchase.objects.exists()


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_checkout_keeps_the_reference_when_the_published_offer_is_withdrawn(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin, client, _, pack, _ = offer(sign_in)
    monkeypatch.setattr(zarinpal, "request_payment", lambda amount, callback, *, mode: AUTHORITY)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda amount, authority, *, mode: REFERENCE)
    identity = post(PURCHASES, client, {"pack_id": pack, "edition": 1}).json()["id"]
    assert Client().delete(f"{ADMIN}/{pack}/publish", **bearer(admin)).status_code == 204
    path = f"{PURCHASES}/{identity}"
    result = post(f"{path}/verify", client).json()
    assert result["status"] == "review" and result["reference"] == REFERENCE
    assert result["access_until"] is None
    assert get(f"{path}/lesson", client).status_code == 404
    assert get(REVIEW, client).status_code == 403
    assert post(f"{REVIEW}/{identity}", client).status_code == 403
    queued = get(REVIEW, admin)
    assert queued["Cache-Control"] == "no-store"
    (item,) = queued.json()["items"]
    assert item["id"] == identity and item["verified_at"]
    assert set(item) == {"id", "verified_at"}
    assert get(f"{REVIEW}/{identity}/reference", admin).status_code == 404
    assert get(path, client).json()["reviewed_at"] is None
    with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID=""):
        assert post(f"{REVIEW}/{identity}", admin).status_code == 204
        acknowledged = get(path, client).json()["reviewed_at"]
        assert acknowledged
        assert post(f"{REVIEW}/{identity}", admin).status_code == 204
        assert get(REVIEW, admin).json()["items"] == []
        receipt = get(path, client).json()
        assert receipt["reviewed_at"] == acknowledged
        assert receipt["status"] == "review" and receipt["access_until"] is None
        assert get(f"{path}/lesson", client).status_code == 404


@override_settings(
    PRELAUNCH=False,
    MOCK_STAGING=False,
    ZARINPAL_LIVE_MERCHANT_ID=MERCHANT,
    ZARINPAL_LIVE_RETURN_URL=f"{RETURN}api/payments/zarinpal/return",
    ZARINPAL_LIVE_LEARNING_CHECKOUT=True,
)
def test_live_pack_pins_merchant_and_accepted_price(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, client, other, pack, _ = offer(sign_in)
    requests: list[str] = []
    checks: list[str] = []
    live_authority = "A" + "r" * 35

    def request(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        assert amount == PRICE and mode == zarinpal.Mode.LIVE
        requests.append(callback)
        return live_authority

    def verify(amount: int, authority: str, *, mode: zarinpal.Mode) -> str:
        assert amount == PRICE and mode == zarinpal.Mode.LIVE
        checks.append(authority)
        return REFERENCE

    monkeypatch.setattr(zarinpal, "request_payment", request)
    monkeypatch.setattr(zarinpal, "verify_payment", verify)
    offer_data = {"pack_id": pack, "edition": 1}
    accepted = offer_data | {"expected_amount": PRICE}
    for payload in (offer_data, offer_data | {"expected_amount": PRICE + 1000}):
        response = post(PURCHASES, client, payload)
        assert response.status_code == 409 and response.json()["detail"] == "payment_amount_changed"
    with override_settings(PRELAUNCH=True):
        assert post(PURCHASES, client, accepted).status_code == 409
    assert requests == [] and not LearningPackPurchase.objects.exists()
    (listed,) = get("/api/learning-packs", client).json()["items"]
    assert listed["live_checkout_available"] and not listed["sandbox_checkout_available"]
    response = post(PURCHASES, client, accepted)
    assert response.status_code == 201
    payment = response.json()
    identity = payment["id"]
    path = f"{PURCHASES}/{identity}"
    assert payment["payment_url"] == zarinpal.payment_url(live_authority, mode=zarinpal.Mode.LIVE)
    assert requests == [f"{RETURN}api/payments/zarinpal/return?learning_checkout={identity}"]
    assert post(f"{path}/resume", client).json() == payment
    assert post(f"{path}/verify", other).status_code == 404
    row = LearningPackPurchase.objects.get(pk=identity)
    assert row.gateway_mode == "live"
    assert row.gateway_account_index and MERCHANT not in row.gateway_account_index
    with override_settings(ZARINPAL_LIVE_MERCHANT_ID="00000000-0000-0000-0000-000000000999"):
        assert post(PURCHASES, client, accepted).status_code == 409
        assert post(f"{path}/resume", client).status_code == 409
        assert post(f"{path}/verify", client).status_code == 503
    assert checks == [] and len(requests) == 1
    with override_settings(ZARINPAL_LIVE_LEARNING_CHECKOUT=False):
        (listed,) = get("/api/learning-packs", client).json()["items"]
        assert not listed["live_checkout_available"]
        assert post(PURCHASES, client, accepted).status_code == 409
        assert post(f"{path}/resume", client).status_code == 409
        result = post(f"{path}/verify", client).json()
        assert (result["status"], result["gateway_mode"], result["reference"]) == (
            "granted",
            "live",
            REFERENCE,
        )
    assert checks == [live_authority]
    assert get(PURCHASES, client).json()["items"][0]["gateway_mode"] == "live"


@override_settings(
    PRELAUNCH=False,
    MOCK_STAGING=False,
    ZARINPAL_LIVE_MERCHANT_ID=MERCHANT,
    ZARINPAL_LIVE_RETURN_URL=f"{RETURN}api/payments/zarinpal/return",
    ZARINPAL_LIVE_LEARNING_CHECKOUT=True,
)
def test_review_discloses_only_an_open_live_payment_to_staff(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin, buyer, other, pack, _ = offer(sign_in)
    monkeypatch.setattr(zarinpal, "request_payment", lambda amount, url, *, mode: "A" + "r" * 35)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda amount, authority, *, mode: REFERENCE)
    identity = post(
        PURCHASES, buyer, {"pack_id": pack, "edition": 1, "expected_amount": PRICE}
    ).json()["id"]
    reference_path = f"{REVIEW}/{identity}/reference"
    assert get(reference_path, admin).status_code == 404
    assert Client().delete(f"{ADMIN}/{pack}/publish", **bearer(admin)).status_code == 204
    assert post(f"{PURCHASES}/{identity}/verify", buyer).json()["status"] == "review"
    (summary,) = get(REVIEW, admin).json()["items"]
    assert summary["id"] == identity and summary["gateway_mode"] == "live"
    assert summary["can_reconcile"] is True
    assert "reference" not in summary and "amount" not in summary and "client" not in summary
    assert get(reference_path, buyer).status_code == 403
    assert post(f"{REVIEW}/{identity}", other).status_code == 403
    detail = get(reference_path, admin)
    assert detail.status_code == 200 and detail["Cache-Control"] == "no-store"
    assert detail.json() == {
        "id": identity,
        "amount": PRICE,
        "reference": REFERENCE,
        "verified_at": summary["verified_at"],
    }
    purchase = LearningPackPurchase.objects.get(pk=identity)
    audit = AccessLog.objects.get(
        purpose=Purpose.LEARNING_PAYMENT_RECONCILIATION, decision=Decision.ALLOWED
    )
    assert audit.subject_id == purchase.client_id and audit.actor.role == Role.ADMIN
    assert post(f"{REVIEW}/{identity}", admin).status_code == 204
    purchase.refresh_from_db()
    assert purchase.reviewed_at and purchase.reviewed_by_id == audit.actor_id
    assert post(f"{REVIEW}/{identity}", admin).status_code == 204
    assert get(reference_path, admin).status_code == 404
    assert get(REVIEW, admin).json()["items"] == []
    buyer_receipt = get(f"{PURCHASES}/{identity}", buyer).json()
    assert buyer_receipt["reference"] == REFERENCE and buyer_receipt["reviewed_at"]
    assert buyer_receipt["status"] == "review" and buyer_receipt["access_until"] is None


@override_settings(PRELAUNCH=True)
def test_test_purchase_grants_only_its_own_pinned_lesson(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin, client, other, pack, _ = offer(sign_in)
    browse = "/api/learning-packs"
    editorial = "/api/admin/learning-packs"
    path = f"{PURCHASES}/test-order"
    quote = {"pack_id": pack, "edition": 1, "expected_amount": PRICE}

    def network_unexpected(*args: object, **kwargs: object) -> str:
        pytest.fail("Test purchases do not use the gateway")

    monkeypatch.setattr(zarinpal, "request_payment", network_unexpected)
    monkeypatch.setattr(zarinpal, "verify_payment", network_unexpected)
    with override_settings(TEST_PHONES=frozenset({make_phone(866)})):
        assert get(editorial, client).status_code == 403
        assert get(editorial, admin).json()["items"][0]["demo_activity"] == {
            "count": 0,
            "subtotal_rial": 0,
        }
        assert get(browse, client).json()["items"][0]["demo_checkout_available"] is True
        assert get(browse, other).json()["items"][0]["demo_checkout_available"] is False
        assert post(path, client, {"pack_id": pack, "edition": 1}).status_code == 422
        assert post(path, client, quote | {"expected_amount": PRICE + 1}).status_code == 409
        assert post(path, client, quote | {"edition": 2}).status_code == 409
        assert post(path, other, quote).status_code == 409
        assert post(path, admin, quote).status_code == 403
        with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN):
            assert post(path, client, quote).status_code == 409
        created = post(path, client, quote)
        assert created.status_code == 201 and created["Cache-Control"] == "no-store"
        receipt = created.json()
        assert receipt["demo"] is True and receipt["status"] == "granted"
        assert receipt["reference"] is None and receipt["access_until"]
        assert post(path, client, quote).json() == receipt
        assert get(editorial, admin).json()["items"][0]["demo_activity"] == {
            "count": 1,
            "subtotal_rial": PRICE,
        }
        assert "demo_activity" not in get(browse, client).json()["items"][0]
        identity = receipt["id"]
        order = f"{PURCHASES}/{identity}"
        assert get(order, other).status_code == 404
        assert get(f"{order}/lesson", other).status_code == 404
        contents = get(f"{order}/lesson", client).json()
        assert contents["text"] == LESSON and contents["worksheet_text"] == WORKSHEET
        endpoint = f"{order}/anonymous-feedback"
        assert get(endpoint, client).status_code == 404
        assert get(endpoint, other).status_code == 404
        app = Client()
        completed = app.put(
            f"{order}/completion", {"complete": True}, "application/json", **bearer(client)
        )
        assert completed.status_code == 200
        state = get(endpoint, client)
        assert state.status_code == 200 and state["Cache-Control"] == "no-store"
        vote = {"edition": 1, "version": state.json()["version"], "helpful": True}
        assert post(endpoint, client, vote | {"edition": 2}).status_code == 404
        assert post(endpoint, client, vote).status_code == 204
        assert post(endpoint, client, vote | {"helpful": False}).status_code == 204
        assert get(endpoint, client).json()["submitted"] is True
        report = f"{editorial}/{pack}/editions/1/feedback"
        assert get(report, admin).json() == {"band": "collecting"}
        assert app.delete(f"{editorial}/{pack}/publish", **bearer(admin)).status_code == 204
        assert get(report, admin).json() == {"band": "suppressed"}
        assert get(f"{order}/lesson", client).status_code == 200
        assert post(endpoint, client, vote).status_code == 404
        stored = LearningPackPurchase.objects.get(pk=identity)
        assert stored.authority_ct is None and stored.authority_index is None
        assert stored.reference_ct is None and stored.reference_index is None
        with override_settings(PRELAUNCH=False):
            assert get(editorial, admin).json()["items"][0]["demo_activity"] is None
            assert post(path, client, quote).status_code == 409
            assert get(f"{order}/lesson", client).status_code == 404
        with override_settings(TEST_PHONES=frozenset()):
            assert get(f"{order}/lesson", client).status_code == 404
        LearningPackPurchase.objects.filter(pk=identity).update(access_until=timezone.now())
        assert get(f"{order}/lesson", client).status_code == 404


@override_settings(PRELAUNCH=True)
def test_instructor_preview_is_a_read_only_prelaunch_calculation(
    sign_in: Callable[..., str],
) -> None:
    admin, client, _, pack, _ = offer(sign_in)
    base = f"{ADMIN}/{pack}/demo-instructor-share"
    record = LearningPack.objects.filter(pk=pack)
    record.update(demo_activation_count=1, demo_activation_subtotal_rial=101)
    assert get(f"{base}?basis_points=5000", client).status_code == 403
    assert get(base, admin).status_code == 422
    assert get(f"{base}?basis_points=10001", admin).status_code == 422
    half = get(f"{base}?basis_points=5000", admin)
    assert half["Cache-Control"] == "no-store"
    assert half.json() == {"subtotal_rial": "101", "platform_rial": "51", "instructor_rial": "50"}
    assert get(f"{base}?basis_points=0", admin).json()["instructor_rial"] == "101"
    assert get(f"{base}?basis_points=10000", admin).json()["instructor_rial"] == "0"
    assert post(base, admin, {"basis_points": 5000}).status_code == 405
    assert record.get().demo_activation_subtotal_rial == 101
    with override_settings(PRELAUNCH=False):
        assert get(f"{base}?basis_points=5000", admin).status_code == 404
