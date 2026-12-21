"""Bounded read-only Pulse measurements from a verified checkpoint.

Values are engineering outputs. No reference intervals, diagnosis, assessment
implementation or inference is supplied by this adapter.
"""
from __future__ import annotations

import math
from numbers import Real
from pathlib import Path
import re
import tempfile

from contracts.platform_v1 import canonical_sha256
from pulse_adapter import FIELDS, PIN, PROFILE, STEP_MS, MAX_BYTES, PhysiologyError, digest, finite_values

PANEL = "pulse-basic-v1"
VERSION = "pulse-laboratory/1"
# code, request kind, request name, substance, native unit, output unit,
# conversion multiplier, inclusive engineering guard bounds.
MEASUREMENTS = (
    ("blood-ph", "physiology", "BloodPH", None, None, "1", 1, 0, 14),
    ("hematocrit", "physiology", "Hematocrit", None, None, "%", 100, 0, 100),
    ("red-blood-cells", "physiology", "RedBloodCellCount", None, "count", "1/uL", 1, 0, 20_000_000),
    ("white-blood-cells", "physiology", "WhiteBloodCellCount", None, "count", "1/uL", 1, 0, 200_000),
    ("urea-nitrogen", "physiology", "BloodUreaNitrogenConcentration", None, "mass", "mg/dL", 1, 0, 500),
    ("glucose", "substance", "BloodConcentration", "Glucose", "mass", "mg/dL", 1, 0, 3000),
    ("creatinine", "substance", "BloodConcentration", "Creatinine", "mass", "mg/dL", 1, 0, 100),
    # Pulse returns mass concentration in mg/dL. 1000 mg = 1 g.
    ("hemoglobin", "substance", "BloodConcentration", "Hemoglobin", "mass", "g/dL", 0.001, 0, 40),
)


# Native concentration requests below return mass in mg/dL. Conversion to
# mmol/L uses 10 / molar mass (g/mol). These are engineering guards only.
CHEMISTRY = (
    ("sodium", "substance", "BloodConcentration", "Sodium", "mass", "mmol/L", 10 / 22.98976928, 0, 250),
    ("potassium", "substance", "BloodConcentration", "Potassium", "mass", "mmol/L", 10 / 39.0983, 0, 20),
    ("chloride", "substance", "BloodConcentration", "Chloride", "mass", "mmol/L", 10 / 35.45, 0, 250),
    ("bicarbonate", "substance", "BloodConcentration", "Bicarbonate", "mass", "mmol/L", 10 / 61.0168, 0, 100),
    ("albumin", "substance", "BloodConcentration", "Albumin", "mass", "g/dL", 0.001, 0, 10),
    ("total-protein", "physiology", "TotalProteinConcentration", None, "protein", "g/dL", 1, 0, 20),
    ("glucose", "substance", "BloodConcentration", "Glucose", "mass", "mg/dL", 1, 0, 3000),
    ("creatinine", "substance", "BloodConcentration", "Creatinine", "mass", "mg/dL", 1, 0, 100),
    ("urea-nitrogen", "physiology", "BloodUreaNitrogenConcentration", None, "mass", "mg/dL", 1, 0, 500),
)
GAS = (
    ("blood-ph", "physiology", "BloodPH", None, None, "1", 1, 0, 14),
    ("arterial-oxygen-pressure", "physiology", "ArterialOxygenPressure", None, "pressure", "mmHg", 1, 0, 800),
    ("arterial-carbon-dioxide-pressure", "physiology", "ArterialCarbonDioxidePressure", None, "pressure", "mmHg", 1, 0, 300),
    ("oxygen-saturation", "physiology", "OxygenSaturation", None, None, "%", 100, 0, 100),
    CHEMISTRY[3],
)
HEMODYNAMICS = (
    ("systolic-pressure", "physiology", "SystolicArterialPressure", None, "pressure", "mmHg", 1, 0, 800),
    ("diastolic-pressure", "physiology", "DiastolicArterialPressure", None, "pressure", "mmHg", 1, 0, 800),
    ("mean-arterial-pressure", "physiology", "MeanArterialPressure", None, "pressure", "mmHg", 1, 0, 800),
    ("cardiac-output", "physiology", "CardiacOutput", None, "flow", "L/min", 1, 0, 50),
    ("ejection-fraction", "physiology", "HeartEjectionFraction", None, None, "%", 100, 0, 100),
    ("end-tidal-co2", "physiology", "EndTidalCarbonDioxidePressure", None, "pressure", "mmHg", 1, 0, 300),
)
PANELS = {
    PANEL: ("Pulse laboratory panel", MEASUREMENTS),
    "pulse-chemistry-v1": ("Pulse chemistry panel", CHEMISTRY),
    "pulse-gas-v1": ("Pulse blood gas panel", GAS),
    "pulse-hemodynamics-v1": ("Pulse hemodynamics", HEMODYNAMICS),
}


def convert(values, panel=PANEL):
    """Keep missing and out-of-guard values unavailable, without substituting."""
    if panel not in PANELS or not isinstance(values, (tuple, list)) or len(values) != len(PANELS[panel][1]):
        raise PhysiologyError()
    result = []
    for spec, raw in zip(PANELS[panel][1], values):
        code, _, _, _, _, unit, factor, low, high = spec
        value = raw * factor if type(raw) in (int, float) and math.isfinite(raw) else None
        valid = value is not None and math.isfinite(value) and low <= value <= high
        result.append({"code": code, "unit": unit, "value": value if valid else None,
                       "status": "available" if valid else "unavailable"})
    return result


def decode_row(row, source_ms, expected_vitals, panel=PANEL):
    """Require the clock and vital binding while preserving missing lab values."""
    row = [float(value) if isinstance(value, Real) and not isinstance(value, bool) else None for value in row]
    split = 1 + len(FIELDS)
    if (panel not in PANELS or len(row) != split + len(PANELS[panel][1]) or type(row[0]) not in (int, float)
            or not math.isfinite(row[0]) or abs(row[0] - source_ms / 1000) > 1e-6
            or len(expected_vitals) != len(FIELDS)
            or not all(type(a) in (int, float) and math.isfinite(a) and math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-6)
                       for a, b in zip(row[1:split], expected_vitals))):
        raise PhysiologyError("restore_blocked")
    return convert(row[split:], panel)


def read_native(runtime, blob, source_ms, expected_vitals, panel=PANEL):
    """Restore a separate native engine. Never mutate the live continuation."""
    if (not isinstance(blob, bytes) or not 0 < len(blob) <= MAX_BYTES or type(source_ms) is not int
            or source_ms < 0 or source_ms % STEP_MS or not finite_values(expected_vitals)):
        raise PhysiologyError("restore_blocked")
    if panel not in PANELS:
        raise PhysiologyError()
    runtime._setup()
    try:
        from pulse.cdm.engine import SEDataRequest, SEDataRequestManager
        from pulse.cdm.scalars import FrequencyUnit, PressureUnit, AmountPerVolumeUnit, MassPerVolumeUnit, VolumePerTimeUnit
        requests = [SEDataRequest.create_physiology_request(
            name, unit=FrequencyUnit.Per_min if unit == "1/min" else PressureUnit.mmHg)
            for _, name, unit, _ in FIELDS]
        # Pulse deduplicates identical requests. Reuse the vital columns for
        # panel measurements that request the same native quantity.
        positions = {("physiology", name, None, "pressure" if unit == "mmHg" else "frequency"): i + 1
                     for i, (_, name, unit, _) in enumerate(FIELDS)}
        panel_positions = []
        units = {"count": AmountPerVolumeUnit.ct_Per_uL, "mass": MassPerVolumeUnit.mg_Per_dL,
                 "protein": MassPerVolumeUnit.g_Per_dL, "pressure": PressureUnit.mmHg,
                 "flow": VolumePerTimeUnit.L_Per_min, None: None}
        for _, kind, name, substance, unit, *_ in PANELS[panel][1]:
            key = (kind, name, substance, unit)
            if key not in positions:
                positions[key] = len(requests) + 1
                requests.append(SEDataRequest.create_physiology_request(name, unit=units[unit]) if kind == "physiology"
                                else SEDataRequest.create_substance_request(substance, name, unit=units[unit]))
            panel_positions.append(positions[key])
        with tempfile.TemporaryDirectory(prefix="pulse-laboratory-", ignore_cleanup_errors=True) as td:
            path = Path(td) / "state.bin"
            path.write_bytes(blob)
            engine = runtime.engine_cls()
            engine.log_to_console(False)
            engine.set_log_filename(str(Path(td) / "native.log"))
            if not engine.serialize_from_file(str(path), SEDataRequestManager(requests)):
                raise PhysiologyError("restore_blocked")
            row = list(engine.pull_data())
            if len(row) != len(requests) + 1:
                raise PhysiologyError("restore_blocked")
            result = decode_row(row[:len(FIELDS) + 1] + [row[i] for i in panel_positions],
                                source_ms, expected_vitals, panel)
            del engine
            return result
    except PhysiologyError:
        raise
    except Exception as exc:
        raise PhysiologyError() from exc


def capture(runtime, blob, source_ms, vitals, play_id, case_version, order_id, revision, capture_ms, panel=PANEL, profile=PROFILE):
    observations = read_native(runtime, blob, source_ms, vitals, panel)
    body = {"schema": VERSION, "panel_id": panel, "engine_pin": PIN, "profile": profile,
            "playthrough_id": play_id, "case_version_id": case_version, "order_id": order_id,
            "source_revision": revision, "capture_at_ms": capture_ms, "source_time_ms": source_ms,
            "checkpoint_sha256": digest(blob), "observations": observations}
    return {"body": body, "sha256": canonical_sha256(body)}


def validate_sample(sample, play, order_id, order):
    try:
        if not isinstance(sample, dict) or set(sample) != {"body", "sha256"}:
            raise ValueError()
        b = sample["body"]
        keys = {"schema", "panel_id", "engine_pin", "profile", "playthrough_id", "case_version_id",
                "order_id", "source_revision", "capture_at_ms", "source_time_ms", "checkpoint_sha256", "observations"}
        if (set(b) != keys or canonical_sha256(b) != sample["sha256"] or b["schema"] != VERSION
                or b["panel_id"] not in PANELS or b["panel_id"] != order["panel_id"] or b["engine_pin"] != PIN
                or b["profile"] != play["physiology"]["profile"]
                or b["playthrough_id"] != play["playthrough_id"] or b["case_version_id"] != play["case_version_id"]
                or b["order_id"] != order_id or b["capture_at_ms"] != order["capture_at_ms"]
                or b["source_time_ms"] != order["capture_at_ms"] // STEP_MS * STEP_MS
                or type(b["source_revision"]) is not int or not 0 <= b["source_revision"] <= play["revision"]
                or not isinstance(b["checkpoint_sha256"], str)
                or re.fullmatch(r"[0-9a-f]{64}", b["checkpoint_sha256"]) is None
                or not isinstance(b["observations"], list) or len(b["observations"]) != len(PANELS[b["panel_id"]][1])):
            raise ValueError()
        for observation, spec in zip(b["observations"], PANELS[b["panel_id"]][1]):
            code, _, _, _, _, unit, _, low, high = spec
            if (set(observation) != {"code", "unit", "value", "status"} or observation["code"] != code
                    or observation["unit"] != unit):
                raise ValueError()
            value = observation["value"]
            if observation["status"] == "unavailable" and value is None:
                continue
            if (observation["status"] != "available" or type(value) not in (int, float)
                    or not math.isfinite(value) or not low <= value <= high):
                raise ValueError()
        return b
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("invalid laboratory sample") from exc


def validate_orders(play):
    lab = play["laboratory"]
    if set(lab) != {"schema", "orders"} or lab["schema"] != "pulse-laboratory-orders/1":
        raise ValueError("invalid laboratory state")
    orders = lab["orders"]
    if not isinstance(orders, dict) or len(orders) > 32:
        raise ValueError("invalid laboratory orders")
    for order_id, order in orders.items():
        if (not isinstance(order_id, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", order_id) is None
                or set(order) != {"panel_id", "ordered_at_ms", "capture_at_ms", "process_at_ms", "release_at_ms",
                                  "status", "validated", "sample", "released_at_ms"}
                or order["panel_id"] not in PANELS or type(order["ordered_at_ms"]) is not int
                or not 0 <= order["ordered_at_ms"] <= play["elapsed_ms"]
                or (order["capture_at_ms"], order["process_at_ms"], order["release_at_ms"]) !=
                   tuple(order["ordered_at_ms"] + delta for delta in (1000, 2000, 3000))
                or order["status"] not in {"ordered", "processing", "released", "cancelled"}
                or type(order["validated"]) is not bool):
            raise ValueError("invalid laboratory order")
        status, now = order["status"], play["elapsed_ms"]
        if order["sample"] is not None:
            validate_sample(order["sample"], play, order_id, order)
        if status != "cancelled":
            if ((status == "ordered") != (now < order["capture_at_ms"])
                    or (order["sample"] is None) != (status == "ordered")
                    or order["validated"] != (now >= order["process_at_ms"])
                    or (status == "processing" and now >= order["release_at_ms"])):
                raise ValueError("invalid laboratory boundary")
        if status == "released":
            if order["released_at_ms"] != order["release_at_ms"] or now < order["release_at_ms"]:
                raise ValueError("invalid laboratory release")
        elif order["released_at_ms"] is not None:
            raise ValueError("private laboratory result released")


def projection(play, available):
    orders = []
    for order_id, order in play.get("laboratory", {}).get("orders", {}).items():
        item = {"order_id": order_id, "panel_id": order["panel_id"], "status": order["status"],
                "ordered_at_ms": order["ordered_at_ms"]}
        if order["status"] == "released":
            body = validate_sample(order["sample"], play, order_id, order)
            item.update({"released_at_ms": order["released_at_ms"], "source_time_ms": body["source_time_ms"],
                         "source_revision": body["source_revision"], "sha256": order["sample"]["sha256"],
                         "adapter_version": VERSION, "engine_pin": PIN, "observations": body["observations"]})
        orders.append(item)
    return {"panel_id": PANEL, "panels": [{"id": key, "label": spec[0]} for key, spec in PANELS.items()],
            "available": available, "orders": orders}


def evidence(play):
    return [{"kind": "laboratory", "order_id": key, "panel_id": order["panel_id"],
             "source_revision": order["sample"]["body"]["source_revision"],
             "source_time_ms": order["sample"]["body"]["source_time_ms"],
             "released_at_ms": order["released_at_ms"], "sha256": order["sample"]["sha256"]}
            for key, order in play.get("laboratory", {}).get("orders", {}).items()
            if order["status"] == "released" and order["released_at_ms"] <= play["elapsed_ms"]]
