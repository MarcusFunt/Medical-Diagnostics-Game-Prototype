"""Bounded fictional leukocyte lineage extension over the v24 body."""
import math
from types import MappingProxyType
from pathology_composition import Composition, Variable
import body_model_v24 as previous

VERSION = "whole-body-leukocytes/1"
# Independent response scales in hours. These are teaching assumptions.
TAU_H = MappingProxyType({
    "neutrophil_production_loss": 72, "neutrophil_consumption": 8,
    "neutrophil_demargination": 1, "lymphocyte_depletion": 48,
    "lymphocyte_expansion": 96, "eosinophil_expansion": 96,
    "monocyte_expansion": 72, "leukocyte_production_loss": 120,
})
MARKERS = MappingProxyType({k: Variable("10^9/L", 0, 60) for k in (
    "neutrophil_absolute", "lymphocyte_absolute", "monocyte_absolute",
    "eosinophil_absolute", "basophil_absolute")})


def clip(x, low, high):
    return min(high, max(low, x))


def evaluate(mechanisms, baselines, durations):
    if (not isinstance(mechanisms, dict) or not isinstance(durations, dict)
            or set(mechanisms) != set(durations)
            or any(type(t) not in (int, float) or not math.isfinite(t) or not 0 <= t <= 87600
                   for t in durations.values())):
        raise ValueError("invalid leukocyte history")
    new = {k:v for k,v in mechanisms.items() if k in TAU_H}
    old = {k:v for k,v in mechanisms.items() if k not in TAU_H}
    if any(type(v) not in (int, float) or not math.isfinite(v) or not 0 < v <= 1 for v in new.values()):
        raise ValueError("invalid leukocyte severity")
    old_state, kinetics = previous.evaluate(old, baselines, {k:durations[k] for k in old})
    v = dict(old_state.values)
    drive = {k: s * -math.expm1(-durations[k]/TAU_H[k]) for k,s in new.items()}
    d = lambda k: drive.get(k, 0)
    total, fraction = v["white_cells"], v["neutrophil_fraction"]
    # Partition the non-neutrophil remainder using illustrative adult allocations
    # informed by the independent cohort comparison in leukocyte_reference_audit. New lineage effects act
    # on absolute counts before the total and fraction are reconstructed.
    remainder = total * (1-fraction)
    common = 1 - .97*d("leukocyte_production_loss")
    neut = (total*fraction*(1-.98*d("neutrophil_production_loss"))
            *(1-.95*d("neutrophil_consumption")) + 5*d("neutrophil_demargination"))*common
    lymph = (remainder*.83*(1-.97*d("lymphocyte_depletion"))
             + 12*d("lymphocyte_expansion"))*common
    mono = (remainder*.085 + 2.5*d("monocyte_expansion"))*common
    eos = (remainder*.065 + 3*d("eosinophil_expansion"))*common
    baso = remainder*.02*common
    counts = [clip(x, 0, 60) for x in (neut, lymph, mono, eos, baso)]
    total = sum(counts)
    if total > 60:
        counts = [x*60/total for x in counts]
        total = sum(counts)
    if total <= 0:
        raise ValueError("empty leukocyte compartment")
    v.update(zip(MARKERS, counts))
    v["white_cells"] = total
    v["neutrophil_fraction"] = counts[0]/total
    contributions = dict(old_state.contributions)
    contributions.update({k + "_drive": ((k, value),) for k,value in drive.items()})
    return Composition(MappingProxyType(v), MappingProxyType(contributions)), kinetics
