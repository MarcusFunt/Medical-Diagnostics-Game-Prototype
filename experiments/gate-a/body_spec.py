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

    @property
    def body_mass_index(self):
        return self.weight_kg / (self.height_cm / 100) ** 2


@dataclass(frozen=True)
class DiseaseLoad:
    """The acute mechanisms of one encounter.

    `mechanisms` maps a mechanism id from the whole-body model to a severity in
    (0, 1]. `elapsed_hours` is how long the mechanisms have been acting, which
    the time-dependent parts of the model need; a chronic presentation uses the
    upper bound.
    """

    mechanisms: Mapping[str, float]
    elapsed_hours: float = 24.0

    def __post_init__(self):
        if (not isinstance(self.mechanisms, Mapping)
                or any(not isinstance(key, str) or not key or not _finite(value)
                       or not 0 < value <= 1 for key, value in self.mechanisms.items())
                or not _finite(self.elapsed_hours) or not 0 <= self.elapsed_hours <= 8760):
            raise ValueError("invalid disease load")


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


def sex_factor(sex):
    if sex not in SEXES:
        raise ValueError("invalid sex")
    return 1.0 if sex == "male" else 0.0
