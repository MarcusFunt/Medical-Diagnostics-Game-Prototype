"""Released, checkpoint-bound Pulse traces and an idealized flow velocity estimate."""
import hashlib
import math
import re

from contracts.platform_v1 import canonical_sha256, require_valid
from pulse_adapter import PhysiologyError, STEP_MS, MAX_BYTES, finite_values
from waveform_store import encode_waveform, get as get_waveform, public_manifest, validate_waveform_manifest
from pulse_cardio import TRACE_ID as CARDIO_TRACE, CHANNELS as CARDIO_CHANNELS

DURATION_MS = 4000
VERSION = "pulse-traces/1"
DOPPLER_TRACE = "pulse-doppler-velocity-v1"
# Fixed engineering geometry. Native LeftHeart Outflow is requested in mL/s.
# 1 mL = 1 cm³, so dividing by cm² yields the mean speed in cm/s.
DOPPLER_AREA_CM2 = 3.0
SPECS = {
    CARDIO_TRACE: {"label": "Pulse synchronized cardiovascular recording", "channels": CARDIO_CHANNELS},
    "pulse-arterial-pressure-v1": {"label": "Pulse arterial pressure waveform", "code": "arterial-pressure",
                                  "channel": "Arterial pressure", "unit": "mm[Hg]"},
    "pulse-capnography-v1": {"label": "Pulse capnography waveform", "code": "tracheal-co2",
                            "channel": "Tracheal CO2 pressure", "unit": "mm[Hg]"},
    DOPPLER_TRACE: {"label": "Pulse Doppler velocity estimate", "code": "left-heart-outflow-velocity-estimate",
                    "channel": "Left-heart outflow velocity estimate", "unit": "cm/s"},
}


def channels_for(spec):
    return spec.get("channels") or [{"code": spec["code"], "label": spec["channel"], "unit": spec["unit"],
                                    "scale": 1, "offset": 0}]


def trace_value(trace_id, raw):
    """Convert bounded native samples without inventing missing measurements."""
    if trace_id not in SPECS:
        raise ValueError("unknown Pulse trace")
    limit = 3000 if trace_id == DOPPLER_TRACE else 800 if trace_id == "pulse-arterial-pressure-v1" else 300
    if not math.isfinite(raw) or not 0 <= raw <= limit:
        raise PulseSignalUnavailable()
    return raw / DOPPLER_AREA_CM2 if trace_id == DOPPLER_TRACE else raw


def create_tables(connection):
    connection.execute("""CREATE TABLE IF NOT EXISTS pulse_trace_origins (
        playthrough_id TEXT NOT NULL, order_id TEXT NOT NULL, snapshot BLOB NOT NULL,
        PRIMARY KEY(playthrough_id, order_id))""")


def origin(connection, play, order_id, order):
    row = connection.execute("SELECT snapshot FROM pulse_trace_origins WHERE playthrough_id=? AND order_id=?",
                             (play["playthrough_id"], order_id)).fetchone()
    blob = None if row is None else bytes(row[0])
    if (blob is None or not 0 < len(blob) <= MAX_BYTES or hashlib.sha256(blob).hexdigest() != order["origin_sha256"]):
        raise PhysiologyError("restore_blocked")
    return blob


def acquisition_id(play_id, order_id):
    return "pacq-" + canonical_sha256([play_id, order_id])


def start(connection, play, order_id, trace_id):
    require_valid("Identifier", order_id)
    if trace_id not in SPECS:
        raise ValueError("unknown Pulse trace")
    meta = play["physiology"]
    blob = play["_pulse_blob"]
    order = {"trace_id": trace_id, "ordered_at_ms": play["elapsed_ms"],
             "capture_at_ms": play["elapsed_ms"] + DURATION_MS,
             "process_at_ms": play["elapsed_ms"] + DURATION_MS + 100,
             "release_at_ms": play["elapsed_ms"] + DURATION_MS + 1000,
             "origin_source_ms": meta["source_time_ms"], "origin_sha256": meta["state_sha256"],
             "origin_vitals": list(meta["values"]), "profile": meta["profile"],
             "condition_id": meta.get("condition_id"), "status": "ordered",
             "manifest": None, "source_revision": None, "released_at_ms": None}
    if hashlib.sha256(blob).hexdigest() != order["origin_sha256"]:
        raise PhysiologyError("restore_blocked")
    connection.execute("INSERT INTO pulse_trace_origins VALUES (?,?,?)", (play["playthrough_id"], order_id, blob))
    return order


def validate(connection, play):
    traces = play["pulse_investigations"]
    if set(traces) != {"schema", "orders", "views"} or traces["schema"] != VERSION:
        raise ValueError("invalid Pulse traces")
    orders = traces["orders"]
    if not isinstance(orders, dict) or len(orders) > 16:
        raise ValueError("invalid Pulse trace orders")
    for order_id, o in orders.items():
        require_valid("Identifier", order_id)
        keys = {"trace_id", "ordered_at_ms", "capture_at_ms", "process_at_ms", "release_at_ms", "origin_source_ms",
                "origin_sha256", "origin_vitals", "profile", "condition_id", "status", "manifest",
                "source_revision", "released_at_ms"}
        if (set(o) != keys or o["trace_id"] not in SPECS or type(o["ordered_at_ms"]) is not int
                or not 0 <= o["ordered_at_ms"] <= play["elapsed_ms"]
                or (o["capture_at_ms"], o["process_at_ms"], o["release_at_ms"]) !=
                   tuple(o["ordered_at_ms"] + d for d in (DURATION_MS, DURATION_MS + 100, DURATION_MS + 1000))
                or o["origin_source_ms"] != o["ordered_at_ms"] // STEP_MS * STEP_MS
                or not finite_values(o["origin_vitals"]) or not isinstance(o["origin_sha256"], str)
                or re.fullmatch(r"[a-f0-9]{64}", o["origin_sha256"]) is None
                or o["profile"] != play["physiology"]["profile"]
                or o["condition_id"] != play["physiology"].get("condition_id")
                or o["status"] not in {"ordered", "processing", "released", "cancelled", "unavailable"}):
            raise ValueError("invalid Pulse trace binding")
        origin(connection, play, order_id, o)
        m = o["manifest"]
        if m is None:
            if o["status"] in {"processing", "released"} or o["source_revision"] is not None:
                raise ValueError("missing Pulse trace")
        else:
            spec = SPECS[o["trace_id"]]
            validate_waveform_manifest(m)
            source_ms = o["capture_at_ms"] // STEP_MS * STEP_MS
            if (m["encounter_id"] != play["playthrough_id"] or m["acquisition_id"] != acquisition_id(play["playthrough_id"], order_id)
                    or m["source_revision"] != o["source_revision"] or type(o["source_revision"]) is not int
                    or not 0 <= o["source_revision"] <= play["revision"]
                    or m["acquired_at_ms"] != source_ms or m["shape"] != [DURATION_MS // STEP_MS, len(channels_for(spec))]
                    or m["sampling"] != {"sample_rate_hz": 1000 // STEP_MS, "start_ms": o["origin_source_ms"],
                                         "duration_ms": DURATION_MS}
                    or m["channels"] != channels_for(spec)
                    or m["provenance_id"] != "prov-" + o["trace_id"]):
                raise ValueError("invalid Pulse trace artifact")
            get_waveform(connection, m)
        if o["status"] == "released":
            if m["visibility"] != "released" or m["released_at_ms"] != o["release_at_ms"] or o["released_at_ms"] != o["release_at_ms"]:
                raise ValueError("invalid Pulse trace release")
        elif o["released_at_ms"] is not None or (m is not None and m["visibility"] != "private"):
            raise ValueError("private Pulse trace released")
        now = play["elapsed_ms"]
        if ((o["status"] == "ordered" and now >= o["capture_at_ms"])
                or (o["status"] == "processing" and not o["capture_at_ms"] <= now < o["release_at_ms"])
                or (o["status"] == "unavailable" and now < o["capture_at_ms"])
                or (o["status"] == "released" and now < o["release_at_ms"])):
            raise ValueError("invalid Pulse trace lifecycle")
    views = traces["views"]
    if not isinstance(views, list) or len(views) > 1024:
        raise ValueError("invalid Pulse trace views")
    for view in views:
        if set(view) != {"artifact_id", "order_id", "acquisition_id", "at_ms"}:
            raise ValueError("invalid Pulse trace view")
        order = orders[view["order_id"]]
        m = order["manifest"]
        if (order["status"] != "released" or view["artifact_id"] != m["artifact_id"]
                or view["acquisition_id"] != m["acquisition_id"] or type(view["at_ms"]) is not int
                or not m["released_at_ms"] <= view["at_ms"] <= play["elapsed_ms"]):
            raise ValueError("invalid Pulse trace view")


def capture(connection, runtime, play, order_id, order, end_ms, end_vitals):
    blob = origin(connection, play, order_id, order)
    try:
        rows = runtime.read_trace(blob, order["origin_source_ms"], order["origin_vitals"], end_ms, end_vitals,
                                  order["trace_id"])
    except PulseSignalUnavailable:
        order["status"] = "unavailable"
        return
    spec = SPECS[order["trace_id"]]
    request = {"encounter_id": play["playthrough_id"], "acquisition_id": acquisition_id(play["playthrough_id"], order_id),
               "source_revision": play["revision"] + 1, "source_time_ms": end_ms}
    manifest, data = encode_waveform(rows, channels_for(spec), request=request,
        sampling={"sample_rate_hz": 1000 // STEP_MS, "start_ms": order["origin_source_ms"], "duration_ms": DURATION_MS},
        provenance_id="prov-" + order["trace_id"])
    from waveform_store import put as put_waveform
    put_waveform(connection, manifest, data)
    order.update(status="processing", manifest=manifest, source_revision=request["source_revision"])


class PulseSignalUnavailable(RuntimeError):
    """The native engine did not provide a complete bounded signal."""


def projection(play, available):
    import pulse_conditions
    orders = []
    for order_id, o in play.get("pulse_investigations", {}).get("orders", {}).items():
        item = {"order_id": order_id, "trace_id": o["trace_id"], "status": o["status"], "ordered_at_ms": o["ordered_at_ms"]}
        if o["status"] == "released":
            item.update(artifact=public_manifest(o["manifest"]), released_at_ms=o["released_at_ms"])
        orders.append(item)
    condition_id = play["physiology"].get("condition_id")
    condition = None
    if condition_id:
        try:
            condition = {"id": condition_id, "label": pulse_conditions.descriptor(condition_id)[0]["label"]}
        except (OSError, KeyError, TypeError, ValueError):
            pass
    return {"available": available, "condition": condition,
            "traces": [{"id": key, "label": spec["label"]} for key, spec in SPECS.items()], "orders": orders}


def evidence(play):
    result = []
    for order_id, o in play.get("pulse_investigations", {}).get("orders", {}).items():
        if o["status"] == "released":
            m = o["manifest"]
            result.append({"kind": "waveform", "artifact_id": m["artifact_id"], "order_id": order_id,
                "investigation_id": o["trace_id"], "investigation_version": VERSION,
                "acquisition_id": m["acquisition_id"], "source_revision": m["source_revision"],
                "acquired_at_ms": m["acquired_at_ms"], "released_at_ms": m["released_at_ms"], "sha256": m["sha256"],
                "provenance_id": m["provenance_id"], "provider_id": "pulse-native", "provider_version": VERSION})
    return result
