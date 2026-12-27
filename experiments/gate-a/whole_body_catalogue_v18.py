# Frozen catalogue for adult-whole-body-v18. Changes require a new version.
"""One catalogue mapping a diagnosis to the mechanisms that produce it.

Every playable condition is named here once, in plain clinical language, with
the mechanisms the whole-body model must run and how long each has been
acting. Nothing else in the game decides what a case is: the population draws
from this catalogue, the interview answers are derived from the same entry, and
grading checks the mechanisms it names rather than the labels a panel happens
to print.

Severities and durations are ranges. A case draws inside them from its seed, so
two cases of the same condition are not the same patient.
"""
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

HOUR = 3600000

# Which exposures a condition may assert about the patient's life. The body
# turns these into mechanism load, so an exposure stated here is a fact the
# measurements already know about.
WOMEN_ONLY = frozenset(("menstrual_blood_loss", "pregnancy_trimester"))


@dataclass(frozen=True)
class Condition:
    """One answer in the diagnosis list, and the body that produces it."""

    condition_id: str
    label: str
    # mechanism -> (lowest severity, highest severity)
    mechanisms: Mapping[str, tuple[float, float]]
    # mechanism -> (shortest duration in hours, longest duration in hours)
    durations: Mapping[str, tuple[float, float]]
    # The mechanisms a correct answer depends on. Grading asks whether the
    # released evidence shows these, not whether a label matched.
    defining: tuple[str, ...]
    # Exposures the generator may state for this condition, with their range.
    exposures: Mapping[str, tuple[float, float]] = field(
        default_factory=lambda: MappingProxyType({}))
    # What the patient says when asked, where the body cannot answer for itself.
    narrative: Mapping[str, str] = field(
        default_factory=lambda: MappingProxyType({}))

    def __post_init__(self):
        if (not self.condition_id or not self.label or not self.mechanisms
                or set(self.defining) - set(self.mechanisms)
                or set(self.durations) - set(self.mechanisms)
                or any(not 0 < low <= high <= 1 for low, high in self.mechanisms.values())
                or any(not 0 <= low <= high <= 87600 for low, high in self.durations.values())):
            raise ValueError("invalid condition: " + str(self.condition_id))


def _c(condition_id, label, mechanisms, durations, defining, exposures=(), narrative=()):
    return Condition(condition_id, label,
                     MappingProxyType(dict(mechanisms)), MappingProxyType(dict(durations)),
                     tuple(defining), MappingProxyType(dict(exposures)),
                     MappingProxyType(dict(narrative)))


WEEK = 168.0
MONTH = 730.0
YEAR = 8760.0

CONDITIONS = (
    _c("iron_deficiency_anaemia", "Iron deficiency anaemia",
       {"iron_deficiency": (0.55, 1.0), "menstrual_iron_loss": (0.3, 0.9)},
       {"iron_deficiency": (6 * MONTH, 3 * YEAR), "menstrual_iron_loss": (6 * MONTH, 3 * YEAR)},
       ("iron_deficiency",),
       {"menstrual_blood_loss": (0.5, 1.0)},
       {"blood_loss": "My periods have been heavy for a long time, with clots some months.",
        "diet": "I eat fairly little red meat, mostly bread and vegetables."}),
    _c("iron_deficiency_from_gut_loss", "Iron deficiency anaemia from gastrointestinal blood loss",
       {"iron_deficiency": (0.6, 1.0), "chronic_blood_loss": (0.25, 0.7)},
       {"iron_deficiency": (6 * MONTH, 3 * YEAR), "chronic_blood_loss": (3 * MONTH, 2 * YEAR)},
       ("iron_deficiency", "chronic_blood_loss"),
       {},
       {"blood_loss": "I have noticed my stools looking very dark now and then.",
        "diet": "My appetite has been poorer than it was."}),
    _c("anaemia_of_inflammation", "Anaemia of chronic inflammation",
       {"chronic_inflammation": (0.62, 0.95)},
       {"chronic_inflammation": (3 * MONTH, 3 * YEAR)},
       ("chronic_inflammation",),
       {},
       {"history": "I have had a long-standing inflammatory condition for years.",
        "medication": "I take anti-inflammatory tablets from time to time."}),
    _c("cobalamin_deficiency", "Vitamin B12 deficiency",
       {"cobalamin_deficiency": (0.55, 1.0)},
       {"cobalamin_deficiency": (6 * MONTH, 4 * YEAR)},
       ("cobalamin_deficiency",),
       {},
       {"diet": "I have eaten no meat, fish or dairy for years."}),
    _c("folate_deficiency", "Folate deficiency",
       {"folate_deficiency": (0.75, 1.0), "alcohol_exposure": (0.3, 0.8)},
       {"folate_deficiency": (2 * MONTH, 2 * YEAR), "alcohol_exposure": (2 * MONTH, 2 * YEAR)},
       ("folate_deficiency",),
       {"alcohol_units_per_week": (25.0, 60.0)},
       {"diet": "My meals have been irregular and I rarely eat vegetables."}),
    _c("haemolytic_anaemia", "Haemolytic anaemia",
       {"haemolysis": (0.5, 1.0)},
       {"haemolysis": (2 * 24, 3 * WEEK)},
       ("haemolysis",),
       {},
       {"history": "I have had spells like this before, and my eyes go yellow with them."}),
    _c("acute_blood_loss_anaemia", "Acute blood loss",
       {"acute_blood_loss": (0.45, 1.0), "volume_depletion": (0.2, 0.6)},
       {"acute_blood_loss": (2.0, 60.0), "volume_depletion": (2.0, 60.0)},
       ("acute_blood_loss",),
       {},
       {"blood_loss": "I vomited blood yesterday and felt faint afterwards.",
        "onset": "It came on suddenly, within the last day or so."}),
    _c("community_acquired_pneumonia", "Community-acquired pneumonia",
       {"pneumonic_consolidation": (0.5, 0.95)},
       {"pneumonic_consolidation": (24.0, 10 * 24)},
       ("pneumonic_consolidation",),
       {"pack_years": (0.0, 35.0)},
       {"exposure": "A few people at work have had a chest infection."}),
    _c("acute_asthma", "Acute asthma",
       {"airway_obstruction": (0.55, 1.0)},
       {"airway_obstruction": (3.0, 4 * 24)},
       ("airway_obstruction",),
       {},
       {"history": "I have had asthma since I was a child.",
        "medication": "I use a blue inhaler, more often this week.",
        "exposure": "We took in a cat a fortnight ago."}),
    _c("diabetic_ketoacidosis", "Diabetic ketoacidosis",
       {"ketoacidosis": (0.5, 0.95), "insulin_deficiency": (0.6, 1.0),
        "volume_depletion": (0.3, 0.8)},
       {"ketoacidosis": (8.0, 72.0), "insulin_deficiency": (8.0, 72.0),
        "volume_depletion": (8.0, 72.0)},
       ("ketoacidosis", "insulin_deficiency"),
       {"established_diabetes": (1.0, 1.0)},
       {"history": "I have had type 1 diabetes since my teens.",
        "medication": "I am on insulin, but I have missed several doses while unwell.",
        "fluid_intake": "I have been drinking a lot but still feel dry."}),
    _c("acute_kidney_injury", "Acute kidney injury",
       {"acute_tubular_injury": (0.5, 0.95), "renal_hypoperfusion": (0.3, 0.8),
        "volume_depletion": (0.3, 0.8)},
       {"acute_tubular_injury": (12.0, 5 * 24), "renal_hypoperfusion": (12.0, 5 * 24),
        "volume_depletion": (12.0, 5 * 24)},
       ("acute_tubular_injury",),
       {},
       {"medication": "I have been taking anti-inflammatory tablets for back pain.",
        "fluid_intake": "I have not managed to drink much for the last few days."}),
    _c("chronic_kidney_disease", "Chronic kidney disease",
       {"chronic_nephropathy": (0.5, 0.95)},
       {"chronic_nephropathy": (YEAR, 8 * YEAR)},
       ("chronic_nephropathy",),
       {"established_kidney_disease": (1.0, 1.0), "established_diabetes": (0.0, 1.0)},
       {"history": "My kidneys have been failing slowly for years.",
        "medication": "I take blood pressure tablets."}),
    _c("hypothyroidism", "Primary hypothyroidism",
       {"hypothyroidism": (0.55, 1.0)},
       {"hypothyroidism": (6 * MONTH, 4 * YEAR)},
       ("hypothyroidism",),
       {},
       {"history": "My mother and sister both take thyroid tablets."}),
    _c("thyrotoxicosis", "Thyrotoxicosis",
       {"thyrotoxicosis": (0.5, 1.0)},
       {"thyrotoxicosis": (2 * MONTH, 2 * YEAR)},
       ("thyrotoxicosis",),
       {},
       {"history": "My thyroid has never been checked before."}),
    _c("primary_adrenal_insufficiency", "Primary adrenal insufficiency",
       {"primary_adrenal_insufficiency": (0.5, 1.0)},
       {"primary_adrenal_insufficiency": (MONTH, 2 * YEAR)},
       ("primary_adrenal_insufficiency",),
       {},
       {"history": "I have been getting darker, as if tanned, and craving salty food.",
        "fluid_intake": "I have been thirsty and drinking more than usual."}),
    _c("systolic_heart_failure", "Heart failure with reduced ejection fraction",
       {"systolic_dysfunction": (0.5, 0.9), "pulmonary_congestion": (0.4, 0.9),
        "impaired_filling": (0.2, 0.6)},
       {"systolic_dysfunction": (MONTH, 3 * YEAR), "pulmonary_congestion": (24.0, MONTH),
        "impaired_filling": (MONTH, 3 * YEAR)},
       ("systolic_dysfunction",),
       {"established_heart_failure": (0.0, 1.0), "pack_years": (0.0, 40.0)},
       {"history": "I had a heart attack some years ago.",
        "medication": "I am on a water tablet and a beta blocker."}),
    _c("acute_hepatitis", "Acute hepatocellular injury",
       {"hepatocellular_injury": (0.5, 0.95)},
       {"hepatocellular_injury": (3 * 24, 3 * WEEK)},
       ("hepatocellular_injury",),
       {"alcohol_units_per_week": (0.0, 50.0)},
       {"exposure": "I was abroad last month and ate out a good deal.",
        "medication": "I have been taking paracetamol most days for a sore back."}),
    _c("biliary_obstruction", "Biliary obstruction",
       {"cholestasis": (0.55, 0.95)},
       {"cholestasis": (WEEK, 2 * MONTH)},
       ("cholestasis",),
       {},
       {"history": "I have had attacks of pain under my right ribs after fatty meals."}),
    _c("water_retention_hyponatraemia", "Hyponatraemia from water retention",
       {"water_retention": (0.5, 0.95)},
       {"water_retention": (3 * 24, MONTH)},
       ("water_retention",),
       {"pack_years": (0.0, 45.0)},
       {"fluid_intake": "I have been drinking normally, perhaps a little more.",
        "medication": "I was started on a new tablet for my mood a few weeks ago."}),
    _c("sodium_depletion", "Hypovolaemic hyponatraemia from sodium loss",
       {"sodium_depletion": (0.55, 0.95), "volume_depletion": (0.45, 0.9)},
       {"sodium_depletion": (24.0, WEEK), "volume_depletion": (24.0, WEEK)},
       ("sodium_depletion",),
       {},
       {"fluid_intake": "I have had diarrhoea for days and only sipped water.",
        "onset": "It started about three days ago."}),
    _c("gastrointestinal_alkali_loss", "Normal anion gap acidosis from gastrointestinal alkali loss",
       {"gastrointestinal_alkali_loss": (0.5, 0.95), "volume_depletion": (0.3, 0.8)},
       {"gastrointestinal_alkali_loss": (24.0, WEEK), "volume_depletion": (24.0, WEEK)},
       ("gastrointestinal_alkali_loss",),
       {},
       {"fluid_intake": "I have been going to the toilet constantly and cannot keep up.",
        "onset": "Four days of loose stools now."}),
    _c("gastric_acid_loss", "Metabolic alkalosis from gastric acid loss",
       {"gastric_acid_loss": (0.5, 0.95), "volume_depletion": (0.3, 0.8)},
       {"gastric_acid_loss": (24.0, WEEK), "volume_depletion": (24.0, WEEK)},
       ("gastric_acid_loss",),
       {},
       {"history": "I have been vomiting repeatedly for several days."}),
    _c("lactic_acidosis", "Lactic acidosis",
       {"lactic_acidosis": (0.5, 0.95), "systemic_infection": (0.4, 0.9)},
       {"lactic_acidosis": (4.0, 48.0), "systemic_infection": (12.0, 5 * 24)},
       ("lactic_acidosis",),
       {},
       {"onset": "I have gone downhill fast over the last day."}),
    _c("marrow_suppression", "Marrow suppression",
       {"marrow_suppression": (0.7, 0.95)},
       {"marrow_suppression": (2 * WEEK, 6 * MONTH)},
       ("marrow_suppression",),
       {},
       {"medication": "I have been on tablets that my doctor said affect the blood count."}),
    _c("protein_energy_undernutrition", "Protein-energy undernutrition",
       {"protein_energy_undernutrition": (0.78, 0.95)},
       {"protein_energy_undernutrition": (2 * MONTH, 2 * YEAR)},
       ("protein_energy_undernutrition",),
       {"dietary_iron_restriction": (0.3, 1.0)},
       {"diet": "I have been eating very little for months and have lost weight."}),
    _c("alveolar_hypoventilation", "Alveolar hypoventilation",
       {"alveolar_hypoventilation": (0.5, 0.95)},
       {"alveolar_hypoventilation": (6.0, 3 * 24)},
       ("alveolar_hypoventilation",),
       {},
       {"medication": "I was given strong painkillers after my operation."}),
)

BY_ID = MappingProxyType({condition.condition_id: condition for condition in CONDITIONS})
DIAGNOSES = MappingProxyType({condition.condition_id: condition.label for condition in CONDITIONS})
UNRESOLVED = "whole_body_unresolved"
UNRESOLVED_LABEL = "Abnormality present, cause unresolved"
ALL_DIAGNOSES = MappingProxyType({**DIAGNOSES, UNRESOLVED: UNRESOLVED_LABEL})

if len(BY_ID) != len(CONDITIONS):
    raise ValueError("duplicate condition id")
