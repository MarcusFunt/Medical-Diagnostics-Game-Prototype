"""Stable, server-owned public game-generation routes.

The generation payload is part of request replay identity. Never change a
published route's version or convert its legacy implicit payload to explicit.
Add a new route when introducing a case protocol.
"""
from dataclasses import dataclass
from types import MappingProxyType
import re
import clinical_cases as clinical
import patient_state as patient
import clinical_family_registry as extensions


@dataclass(frozen=True)
class GenerationRoute:
    id:str
    label:str
    group:str
    description:str
    model_version:str|None=None
    practice_version:str|None=None

    def __post_init__(self):
        if (type(self.id) is not str or re.fullmatch(r"new-[a-z][a-z0-9-]{0,62}",self.id) is None
                or any(type(v) is not str or not v.strip() or len(v)>240 for v in (self.label,self.description))
                or self.group not in {"practice","focused"} or
                self.model_version is not None and self.model_version not in patient.SUPPORTED_MODELS or
                self.practice_version is not None and self.practice_version not in clinical.PRACTICE_VERSIONS or
                self.model_version is not None and self.practice_version is not None or
                (self.group=="practice")!=(self.practice_version is not None)):
            raise ValueError("invalid generation route")

    def payload(self,seed):
        return {"seed":seed,**({"model_version":self.model_version} if self.model_version is not None else {}),
                **({"practice_version":self.practice_version} if self.practice_version is not None else {})}

    def public(self):
        return {"id":self.id,"label":self.label,"group":self.group,"description":self.description}


_ENTRIES=(
    GenerationRoute("new-judgment-adrenal","Start focused adrenal judgment practice","practice",
                    "Known adrenal family, fictional measurement variation, and evidence-bound deferral.",practice_version="focused-judgment/adrenal/1"),
    GenerationRoute("new-judgment-thyroid","Start focused thyroid judgment practice","practice",
                    "Known thyroid family, fictional measurement variation, and evidence-bound deferral.",practice_version="focused-judgment/thyroid/1"),
    GenerationRoute("new-judgment-nutrition","Start focused nutritional judgment practice","practice",
                    "Known nutritional family, fictional measurement variation, and evidence-bound deferral.",practice_version="focused-judgment/nutrition/1"),
    GenerationRoute("new-practice-thirteen","Start thirteen-family shared practice","practice",
                    "Thirteen fictional families, including thyroid and nutritional neurological assessment; shared menu, bounded measurement variation and evidence-aware deferral.",practice_version=clinical.THIRTEEN_FAMILY_PRACTICE_VERSION),
    GenerationRoute("new-practice-overlap","Start seven-family metabolic and endocrine practice","practice",
                    "Seven fictional metabolic, mixed-system, acid-base, water-balance, adrenal, thyroid and nutritional families. Shared menu and measurement variation; some reference causes cannot be established from the available observations.",practice_version=clinical.OVERLAP_PRACTICE_VERSION),
    GenerationRoute("new-practice-eleven","Start eleven-family shared practice","practice",
                    "Eleven fictional families including adrenal-axis patterns, shared assessment menu, bounded measurement variation and evidence-aware deferral.",practice_version=clinical.ELEVEN_FAMILY_PRACTICE_VERSION),
    GenerationRoute("new-practice-shared","Start shared-catalog practice","practice",
                    "Ten fictional families with a shared examination and investigation menu. Unmodeled requests are explicitly unavailable, not negative findings; evidence-aware deferral remains available.",practice_version=clinical.SHARED_PRACTICE_VERSION),
    GenerationRoute("new-practice-judgment","Start clinical judgment practice","practice",
                    "Ten possible fictional families with laboratory variation and an explicit, evidence-bound option to defer a specific diagnosis.",practice_version=clinical.JUDGMENT_PRACTICE_VERSION),
    GenerationRoute("new-practice-ten-family","Start ten-family mixed-case practice","practice",
                    "Ten possible fictional case families, including sodium/water balance with measured variation.",practice_version=clinical.TEN_FAMILY_PRACTICE_VERSION),
    GenerationRoute("new-practice-comprehensive","Start comprehensive mixed-case practice","practice",
                    "Nine possible fictional case families, including cardiac, hepatic and cardiorenal assessment.",practice_version=clinical.COMPREHENSIVE_PRACTICE_VERSION),
    GenerationRoute("new-practice-expanded","Start expanded mixed-case practice","practice",
                    "Six possible case families, with fictional laboratory variation.",practice_version=clinical.EXPANDED_PRACTICE_VERSION),
    GenerationRoute("new-practice-measured","Start mixed practice with lab variation","practice",
                    "Earlier five-family practice, with fictional laboratory variation.",practice_version=clinical.MEASURED_PRACTICE_VERSION),
    GenerationRoute("new-practice","Start mixed-case practice","practice",
                    "Earlier five-family practice with ideal authored laboratory measurements.",practice_version=clinical.PRACTICE_VERSION),
    GenerationRoute("new-clinical","Generate new clinical case","focused","Original adult acute assessment."),
    GenerationRoute("new-anaemia","Generate anaemia assessment","focused","Original composable anaemia assessment.",patient.COMPOSED_MODEL),
    GenerationRoute("new-anaemia-varied","Generate varied anaemia assessment","focused","Varied overlapping iron and inflammation markers.",patient.VARIED_MODEL),
    GenerationRoute("new-metabolic","Generate metabolic assessment","focused","Non-ketotic volume and glucose changes.",patient.METABOLIC_MODEL),
    GenerationRoute("new-multisystem","Generate mixed-system assessment","focused","Chronic anaemia and acute metabolic or volume changes.",patient.MULTISYSTEM_MODEL),
    GenerationRoute("new-respiratory","Generate respiratory assessment","focused","Gas exchange and overlapping respiratory findings.",patient.RESPIRATORY_MODEL),
    GenerationRoute("new-acid-base","Generate acid-base assessment","focused","Shared chemistry and arterial gas findings.",patient.ACID_BASE_MODEL),
    GenerationRoute("new-renal","Generate renal assessment","focused","Kidney-function trends and written urinary sediment.",patient.RENAL_MODEL),
    GenerationRoute("new-cardiac","Generate cardiac assessment","focused","Pump and filling clues, BNP and written echo measurements.",patient.CARDIAC_MODEL),
    GenerationRoute("new-hepatic","Generate hepatobiliary assessment","focused","Liver enzymes, bilirubin fractions and overlapping patient reports.",patient.HEPATIC_MODEL),
    GenerationRoute("new-cardiorenal","Generate cardiorenal assessment","focused","Shared cardiac circulation and time-dependent renal clearance.",patient.CARDIORENAL_MODEL),
    GenerationRoute("new-water-balance","Generate sodium/water balance assessment","focused","Overlapping solute-loss and water-retention markers; paired serum and spot urine.",patient.WATER_BALANCE_MODEL),
    GenerationRoute("new-adrenal","Generate adrenal-axis assessment","focused","Fictional overlapping basal hormone-marker and solute-loss patterns; sodium, spot urine and paired cortisol/ACTH.",patient.ADRENAL_MODEL),
)+tuple(GenerationRoute(family.route,family.route_label,"focused",family.description,family.version) for family in extensions.FAMILIES.values())+(GenerationRoute("new-whole-body-focused", "Generate five-pattern whole-body assessment", "focused",
                    "Cross-system fictional cases with corrected physiological clocks and conservation.", patient.WHOLE_BODY_V2_MODEL),)
_ENTRIES += (GenerationRoute("new-whole-body-timed", "Generate timed whole-body assessment", "focused",
                            "Versioned iron and inflammation timing with the existing cross-system patterns.",
                            patient.WHOLE_BODY_V3_MODEL),)
_ENTRIES += (GenerationRoute("new-whole-body-histories", "Generate mixed-history whole-body assessment", "focused",
                            "Independent mechanism histories and bounded renal trajectories.", patient.WHOLE_BODY_V4_MODEL),)
_ENTRIES += (GenerationRoute("new-whole-body-quantities", "Generate quantitative whole-body assessment", "focused",
                            "Calculated oxygen, renal, acid-base and reticulocyte indices.", patient.WHOLE_BODY_V5_MODEL),)
_ENTRIES += (GenerationRoute("new-whole-body-trajectories", "Generate time-resolved whole-body assessment", "focused",
                            "Bounded lactate trajectories and calculated response indices.", patient.WHOLE_BODY_V6_MODEL),)
_ENTRIES += (GenerationRoute("new-whole-body-extended", "Generate extended physiology assessment", "focused",
                            "Haemostasis, mineral and hypoglycaemia patterns with shared observations.", patient.WHOLE_BODY_V7_MODEL),)
_ENTRIES += (GenerationRoute("new-whole-body-leukocytes", "Generate leukocyte physiology assessment", "focused",
                            "Absolute leukocyte differential and mixed lineage patterns.", patient.WHOLE_BODY_V8_MODEL),)
_ENTRIES += (GenerationRoute("new-whole-body-pulmonary", "Generate pulmonary exchange assessment", "focused",
                            "Gas exchange, ventilation and dead-space patterns.", patient.WHOLE_BODY_V9_MODEL),)
_ENTRIES += (GenerationRoute("new-whole-body-acid-base", "Generate respiratory acid-base assessment", "focused",
                            "Acute and sustained ventilation changes with renal adaptation and mixed acid loads.",
                            patient.WHOLE_BODY_V10_MODEL),)
_ENTRIES += (GenerationRoute("new-whole-body-renal-acid", "Generate renal acid-excretion assessment", "focused",
                            "Renal acid excretion, bicarbonate wasting and potassium-linked patterns.",
                            patient.WHOLE_BODY_V11_MODEL),)
ROUTES=MappingProxyType({route.id:route for route in _ENTRIES})
if len(ROUTES)!=len(_ENTRIES):
    raise ValueError("duplicate generation route")


def catalog():
    """No model internals or randomly drawn case family are disclosed."""
    return [route.public() for route in _ENTRIES]
