import pytest

from config.urls import api

pytestmark = pytest.mark.unit


def test_payment_openapi_documents_distinct_routes() -> None:
    specification = api.get_openapi_schema()
    paths = specification["paths"]
    components = specification["components"]["schemas"]

    for path, fields in (
        ("/api/bookings/checkouts", {"slot_id", "expected_amount"}),
        ("/api/me/learning-pack-purchases", {"pack_id", "edition", "expected_amount"}),
        ("/api/me/workshop-checkouts", {"workshop_id", "publication", "amount", "version"}),
        ("/api/me/marketplace-orders", {"revision"}),
    ):
        body = paths[path]["post"]["requestBody"]["content"]["application/json"]["schema"]
        assert set(components[body["$ref"].split("/")[-1]]["properties"]) == fields

    component_refs = set()
    for path in (
        "/api/admin/payment-reviews",
        "/api/admin/learning-pack-payment-reviews",
        "/api/admin/workshop-payment-reviews",
        "/api/admin/marketplace-payment-reviews",
    ):
        response = paths[path]["get"]["responses"][200]["content"]["application/json"]["schema"]
        page = components[response["$ref"].split("/")[-1]]
        component_refs.add(page["properties"]["items"]["items"]["$ref"])
    assert len(component_refs) == 4

    for path, distinguishing_field in (
        ("/api/me/payment-receipts/{checkout_id}", "gateway_mode"),
        ("/api/me/learning-pack-purchases/{identity}", "edition"),
        ("/api/me/workshop-checkouts/{identity}", "expires_at"),
        ("/api/me/marketplace-sandbox-payments/{identity}", "draft_id"),
    ):
        response = paths[path]["get"]["responses"][200]["content"]["application/json"]["schema"]
        assert distinguishing_field in components[response["$ref"].split("/")[-1]]["properties"]
