"""Read selected numeric tracks on the native VitalDB case timeline."""
from importlib.metadata import PackageNotFoundError, version
import math

from .catalog import VITALDB_TRACKS

DECODER_VERSION = "1.7.2"


def read_vital_tracks(path, case_start):
    """Yield track name, sample index, value, unit, unit basis and case-relative seconds."""
    try:
        installed = version("vitaldb")
        if installed != DECODER_VERSION:
            raise RuntimeError(f"Install vitaldb=={DECODER_VERSION} to decode native files")
        from vitaldb import VitalFile
    except (ImportError, PackageNotFoundError) as exc:
        raise RuntimeError("Install tools/clinical_observations/requirements-native.txt "
                           "to decode VitalDB monitor files") from exc
    vf = VitalFile(str(path), track_names=list(VITALDB_TRACKS))
    start = vf.dtstart
    if not start or not math.isfinite(start) or not math.isfinite(case_start):
        raise ValueError("VitalDB native recording has no valid clock origin")
    for name, (_, documented_unit) in VITALDB_TRACKS.items():
        track = vf.trks.get(name)
        if track is None:
            continue
        if track.type != 2:
            raise ValueError(f"Expected a numeric VitalDB track: {name}")
        unit = track.unit or documented_unit
        basis = "source_reported" if track.unit else "source_dictionary"
        for index, record in enumerate(track.recs, 1):
            t = float(record["dt"]) - start + case_start
            value = float(record["val"])
            yield name, index, repr(value), unit, basis, t if math.isfinite(t) else None
