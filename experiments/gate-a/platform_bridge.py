"""Read-only conversion of the legacy public projection to the v1 engineering DTO.

The bridge deliberately rejects released legacy traces. Their display fixture has
no v1 artifact manifest, so conversion would otherwise invent an artifact.
"""
from hashlib import sha256

from contracts.platform_v1 import require_valid

ORDER_STATES = {
    "ordered": "ordered", "captured": "processing", "processing": "processing",
    "ready_withheld": "processing", "released": "released", "cancelled": "cancelled",
    "failed": "failed", "unavailable": "unavailable", "unsupported": "unsupported",
}


def public_projection(projection):
    if projection.status not in {"active", "encounter_complete"}:
        raise ValueError("legacy projection is not an accessible encounter")
    orders, observations = [], []
    for key, order in projection.data.get("orders", {}).items():
        state = ORDER_STATES.get(order["status"])
        if state is None:
            raise ValueError("unknown legacy order status")
        orders.append({"investigation_id": key, "status": state, "ordered_at_ms": order["ordered_at_ms"]})
        if state != "released":
            continue
        result = projection.data.get("released_results", {}).get(key)
        if order["kind"] != "point" or not isinstance(result, dict):
            raise ValueError("legacy artifact requires a verified manifest adapter")
        if result.get("units") != "fixture-unit":
            raise ValueError("unknown legacy unit")
        collected, released = result["collected_at_ms"], result["released_at_ms"]
        if released > projection.elapsed_ms:
            raise ValueError("unreleased legacy result")
        key_bytes = (projection.target_id + "|" + result["acquisition_id"]).encode("utf-8")
        observations.append({
            "observation_id": "legacy-" + sha256(key_bytes).hexdigest()[:32],
            "code": {"system": "local", "code": key}, "value": result["value"],
            "unit": "fixture-unit", "observed_at_ms": collected, "acquired_at_ms": collected,
            "released_at_ms": released, "status": "available", "quality": "engineering_only",
        })
    return require_valid("PublicProjection", {
        "schema_version": 1, "encounter_id": projection.target_id, "revision": projection.revision,
        "time_ms": projection.elapsed_ms, "status": "active" if projection.status == "active" else "complete",
        "observations": observations, "artifacts": [], "orders": orders, "allowed_actions": [],
    })
