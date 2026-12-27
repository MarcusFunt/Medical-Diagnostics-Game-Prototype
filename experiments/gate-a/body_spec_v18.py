"""The input contract the case generator hands to the whole-body model.

The generator owns the narrative: who the patient is, what they remember and
how they tell it. This module owns the part of that narrative which acts on
the body, expressed as numbers the physiology can consume.

Three pieces cross the boundary:

* `Constitution` - stable individual characteristics and set-points. Two
  healthy patients differ here and nowhere else.
* `Exposure` - a fixed historical fact that changes the body before any acute
  illness starts (tobacco, alcohol, established chronic disease, pregnancy).
* `DiseaseLoad` - the acute mechanisms of this encounter with their severity.

Everything here is a bounded fictional teaching model. The coefficients are
engineering assumptions chosen to keep a simulated encounter internally
consistent. They are not clinical prediction equations, reference intervals,
diagnostic criteria or treatment guidance, and nothing here is validated.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from types import MappingProxyType
from typing import Mapping

SPEC_SCHEMA = "whole-body-spec/1"

SEXES = ("female", "male")

# Ten years. A mechanism can be much older than the encounter it presents in,
# and a one-year illness plus the encounter's own hours must still fit.
MAX_HOURS = 87600.0

# Set-points the contract's own fields own. A `baselines` override of one of
# these would let a validated patient evaluate as a different person.
PROTECTED_BASELINES = frozenset((
    "age_years", "male", "height_cm", "weight_kg",
    "marrow_hours", "haemolysis_hours", "acute_hours",
))

# Historical exposures the generator may assert. Each one is converted into
# mechanism load before the acute illness is applied, so a smoker's blood gas
# and a lifelong non-smoker's differ even when both are "well".
EXPOSURES = MappingProxyType({
    # name: (unit, minimum, maximum)
    "pack_years": ("a", 0.0, 80.0),
    "alcohol_units_per_week": ("1/wk", 0.0, 120.0),
    "years_since_quitting": ("a", 0.0, 50.0),
    "established_airflow_obstruction": ("1", 0.0, 1.0),
    "established_kidney_disease": ("1", 0.0, 1.0),
    "established_heart_failure": ("1", 0.0, 1.0),
    "established_liver_disease": ("1", 0.0, 1.0),
    "established_diabetes": ("1", 0.0, 1.0),
    "dietary_iron_restriction": ("1", 0.0, 1.0),
    "menstrual_blood_loss": ("1", 0.0, 1.0),
    "pregnancy_trimester": ("1", 0.0, 3.0),
})


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


@dataclass(frozen=True)
class Constitution:
    """Stable characteristics of one simulated person.

    `baselines` overrides individual set-points by name. The whole-body model
    validates those names; unknown or out-of-range names are rejected there so
    that this contract never silently invents a variable.
    """

    age_years: int
    sex: str
    height_cm: float
    weight_kg: float
    baselines: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self):
        if (type(self.age_years) is not int or not 18 <= self.age_years <= 95
                or self.sex not in SEXES
                or not _finite(self.height_cm) or not 140 <= self.height_cm <= 210
                or not _finite(self.weight_kg) or not 35 <= self.weight_kg <= 200
                or not isinstance(self.baselines, Mapping)
                or any(not isinstance(key, str) or not key or not _finite(value)
                       for key, value in self.baselines.items())):
            raise ValueError("invalid constitution")
        # The fields above own these, and a set-point override that
        # contradicted them would make a validated 45-year-old woman evaluate
        # as an 80-year-old man.
        overlapping = PROTECTED_BASELINES & set(self.baselines)
        if overlapping:
            raise ValueError("set-point override conflicts with a declared field: "
                             + ", ".join(sorted(overlapping)))
        # Freeze the mapping: without this the severity or a set-point could be
        # changed after validation.
        object.__setattr__(self, "baselines", MappingProxyType(dict(self.baselines)))

    @property
    def body_mass_index(self):
        return self.weight_kg / (self.height_cm / 100) ** 2


@dataclass(frozen=True)
class DiseaseLoad:
    """The mechanisms of one encounter, each with its own age.

    `mechanisms` maps a mechanism id from the whole-body model to a severity in
    (0, 1]. `durations` gives how long each of those mechanisms has been acting,
    in hours; anything it omits uses `elapsed_hours`. A patient usually carries
    processes of different ages at once, a kidney failing for a year beside an
    infection two days old, and a single duration made the second reset the
    history of the first.
    """

    mechanisms: Mapping[str, float]
    elapsed_hours: float = 24.0
    durations: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self):
        if (not isinstance(self.mechanisms, Mapping)
                or any(not isinstance(key, str) or not key or not _finite(value)
                       or not 0 < value <= 1 for key, value in self.mechanisms.items())
                or not _finite(self.elapsed_hours) or not 0 <= self.elapsed_hours <= MAX_HOURS
                or not isinstance(self.durations, Mapping)
                or any(key not in self.mechanisms or not _finite(value)
                       or not 0 <= value <= MAX_HOURS for key, value in self.durations.items())):
            raise ValueError("invalid disease load")
        object.__setattr__(self, "mechanisms", MappingProxyType(dict(self.mechanisms)))
        object.__setattr__(self, "durations", MappingProxyType(dict(self.durations)))

    def duration_of(self, mechanism):
        return float(self.durations.get(mechanism, self.elapsed_hours))


@dataclass(frozen=True)
class PatientSpec:
    """One patient, ready for the whole-body model.

    `exposures` holds asserted historical facts by `EXPOSURES` name. The model
    turns them into additional mechanism load, so a history the generator wrote
    and the numbers the player measures cannot drift apart.
    """

    constitution: Constitution
    disease: DiseaseLoad
    exposures: Mapping[str, float] = field(default_factory=dict)
    spec_schema: str = SPEC_SCHEMA

    def __post_init__(self):
        if (not isinstance(self.constitution, Constitution)
                or not isinstance(self.disease, DiseaseLoad)
                or not isinstance(self.exposures, Mapping)
                or self.spec_schema != SPEC_SCHEMA):
            raise ValueError("invalid patient spec")
        object.__setattr__(self, "exposures", MappingProxyType(dict(self.exposures)))
        for name, value in self.exposures.items():
            if name not in EXPOSURES:
                raise ValueError("unknown exposure: " + str(name))
            _, low, high = EXPOSURES[name]
            if not _finite(value) or not low <= value <= high:
                raise ValueError("invalid exposure: " + name)
        if (self.constitution.sex == "male"
                and (self.exposures.get("menstrual_blood_loss")
                     or self.exposures.get("pregnancy_trimester"))):
            raise ValueError("contradictory exposure for this constitution")
        if self.exposures.get("years_since_quitting") and not self.exposures.get("pack_years"):
            raise ValueError("contradictory smoking history")
        if (self.exposures.get("menstrual_blood_loss")
                and self.constitution.age_years > 58):
            raise ValueError("contradictory menstrual history for this age")


# A case report often gives a body mass index and neither height nor weight.
# These representative heights let one be turned into the other, and they are
# a modelling convenience, not a claim about any population.
_REPRESENTATIVE_HEIGHT_CM = MappingProxyType({"female": 165.0, "male": 178.0})


def constitution_from(age_years, sex, *, body_mass_index=None, height_cm=None,
                      weight_kg=None, baselines=None):
    """Build a constitution from whatever the kernel states.

    Give height and weight when the source has them. Where it reports only a
    body mass index, a representative height for the stated sex is used and
    the weight follows from it, so that the index is reproduced exactly.
    """
    if sex not in SEXES:
        raise ValueError("invalid sex")
    if height_cm is None and body_mass_index is not None:
        height_cm = _REPRESENTATIVE_HEIGHT_CM[sex]
    if height_cm is None:
        height_cm = _REPRESENTATIVE_HEIGHT_CM[sex]
    if weight_kg is None:
        if body_mass_index is None:
            raise ValueError("a weight or a body mass index is required")
        if not _finite(body_mass_index) or not 10 <= body_mass_index <= 70:
            raise ValueError("invalid body mass index")
        weight_kg = body_mass_index * (height_cm / 100) ** 2
    return Constitution(age_years=age_years, sex=sex, height_cm=float(height_cm),
                        weight_kg=float(weight_kg), baselines=dict(baselines or {}))


def sex_factor(sex):
    if sex not in SEXES:
        raise ValueError("invalid sex")
    return 1.0 if sex == "male" else 0.0


# How an asserted historical fact becomes mechanism load. Keeping this in one
# place is what stops the written history and the measured numbers drifting
# apart: the generator cannot say "lifelong smoker" without the lungs knowing.
def exposure_mechanisms(exposures):
    """Convert asserted history into mechanism severities."""
    if not isinstance(exposures, Mapping):
        raise ValueError("invalid exposures")
    quit_years = exposures.get("years_since_quitting") or 0.0
    mechanisms = {}

    def add(name, severity):
        severity = min(1.0, max(0.0, severity))
        if severity > 0:
            mechanisms[name] = max(mechanisms.get(name, 0.0), round(severity, 4))

    pack_years = exposures.get("pack_years") or 0.0
    if pack_years:
        # Stopping recovers some, but not all, of the damage.
        add("tobacco_exposure", min(1.0, pack_years / 40) * (1 - 0.5 * min(1.0, quit_years / 15)))
    add("alcohol_exposure", (exposures.get("alcohol_units_per_week") or 0.0) / 60)
    add("airway_obstruction", 0.45 * (exposures.get("established_airflow_obstruction") or 0.0))
    add("chronic_nephropathy", exposures.get("established_kidney_disease") or 0.0)
    heart = exposures.get("established_heart_failure") or 0.0
    add("systolic_dysfunction", 0.6 * heart)
    add("impaired_filling", 0.4 * heart)
    liver = exposures.get("established_liver_disease") or 0.0
    add("hepatic_synthetic_failure", 0.5 * liver)
    add("hepatocellular_injury", 0.3 * liver)
    add("insulin_deficiency", 0.25 * (exposures.get("established_diabetes") or 0.0))
    add("dietary_iron_restriction", exposures.get("dietary_iron_restriction") or 0.0)
    add("menstrual_iron_loss", exposures.get("menstrual_blood_loss") or 0.0)
    add("pregnancy", (exposures.get("pregnancy_trimester") or 0.0) / 3)
    return mechanisms


def mechanisms_for(spec):
    """Every mechanism acting on this patient: the illness and the history."""
    if not isinstance(spec, PatientSpec):
        raise ValueError("invalid patient spec")
    mechanisms = exposure_mechanisms(spec.exposures)
    for name, severity in spec.disease.mechanisms.items():
        mechanisms[name] = max(mechanisms.get(name, 0.0), float(severity))
    return mechanisms


def clocks_for(spec):
    """Each process clock, from the ages of the mechanisms that drive it.

    A clock takes the age of the longest-standing mechanism acting on it, which
    is what the state of that process reflects. A clock no mechanism touches
    keeps the model's own default.
    """
    import body_model_v18 as body_model

    if not isinstance(spec, PatientSpec):
        raise ValueError("invalid patient spec")
    ages = {}
    for mechanism in mechanisms_for(spec):
        age = (spec.disease.duration_of(mechanism)
               if mechanism in spec.disease.mechanisms else spec.disease.elapsed_hours)
        for clock in body_model.clocks_of(mechanism):
            ages[clock] = max(ages.get(clock, 0.0), age)
    return {clock: ages[clock] for clock in body_model.CLOCKS if clock in ages}


def baselines_for(spec):
    """The set-points the graph needs from the constitution and the clocks."""
    if not isinstance(spec, PatientSpec):
        raise ValueError("invalid patient spec")
    constitution = spec.constitution
    return {"age_years": float(constitution.age_years),
            "male": sex_factor(constitution.sex),
            "height_cm": float(constitution.height_cm),
            "weight_kg": float(constitution.weight_kg),
            **clocks_for(spec),
            **{key: float(value) for key, value in constitution.baselines.items()}}
