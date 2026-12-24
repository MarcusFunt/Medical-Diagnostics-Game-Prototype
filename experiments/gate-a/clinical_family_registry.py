"""Registration contract for newly added fictional marker-based families.

Legacy versions retain their existing specialized and pinned implementation.
Future marker families can describe their population, observations, panels,
capabilities and rubric here instead of adding independent version switches.
"""
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping
import thyroid_population
import thyroid_pathology
import thyroid_clinical
import thyroid_evidence
import nutrition_population
import nutrition_pathology
import nutrition_clinical
import nutrition_evidence

@dataclass(frozen=True)
class MarkerFamily:
    version:str
    population:object
    clinical:object
    evidence:object
    condition_ids:tuple[str,...]
    units:Mapping
    qualitative:tuple[str,...]
    exams:tuple[str,...]
    topics:tuple[tuple[str,str],...]
    route:str
    title:str
    route_label:str
    chief_complaint:str
    description:str
    gaps:tuple[tuple[str,str],...]
    reused_panels:frozenset[str]=frozenset()
    exam_labels:Mapping=field(default_factory=dict)

    def __post_init__(self):
        if self.version!=self.population.VERSION or len(set(self.condition_ids))!=len(self.condition_ids) or not set(self.condition_ids)<=set(self.clinical.DIAGNOSES):raise ValueError('invalid family identity')
        if set(self.clinical.PANELS)!=set(self.clinical.MEASURES) or set(self.clinical.PANELS)!=set(self.clinical.METHODS) or set(self.clinical.PANELS)!=set(self.clinical.NOTES):raise ValueError('incomplete family panel contract')
        required_keys={k for specs in self.clinical.MEASURES.values() for k,_,_,_ in specs}
        # Only typography-equivalent unit spellings (not conversions) are
        # allowed for a shared panel's familiar existing display labels.
        equivalent={"10*9/L":{"×10⁹/L"},"10*12/L":{"10¹²/L"},"ug/L":{"µg/L"},"umol/L":{"µmol/L"}}
        if any(self.units.get(k)!=unit and unit not in equivalent.get(self.units.get(k),set()) for specs in self.clinical.MEASURES.values() for k,_,unit,_ in specs):raise ValueError("marker panel/state unit mismatch")
        if not required_keys<=set(self.units) or not set(self.qualitative)<=set(self.units) or any(self.units[k] is not None for k in self.qualitative):raise ValueError('invalid marker family state contract')
        if len(set(self.exams))!=len(self.exams) or len({name for name,_ in self.topics})!=len(self.topics):raise ValueError('duplicate family examination or topic')
        if not isinstance(self.reused_panels,frozenset) or not self.reused_panels<=set(self.clinical.PANELS) or not set(self.exam_labels)<=set(self.exams):raise ValueError("invalid shared panel or exam declaration")
        object.__setattr__(self,'units',MappingProxyType(dict(self.units)))
        object.__setattr__(self,'exam_labels',MappingProxyType(dict(self.exam_labels)))

THYROID=MarkerFamily(thyroid_population.VERSION,thyroid_population,thyroid_clinical,thyroid_evidence,
 (thyroid_pathology.PRIMARY,thyroid_pathology.CENTRAL,thyroid_pathology.EXCESS,thyroid_pathology.ILLNESS),
 {'tsh':'mIU/L','free_t4':'pmol/L','free_t3':'pmol/L','observed_tremor':None,'slowed_responses':None},
 ('observed_tremor','slowed_responses'),('general','cardiovascular'),
 (('temperature_preference',r'\b(?:heat intolerance|cold intolerance|(?:feel|felt|feeling|been|get|getting) (?:unusually |more |too |very )?(?:hot|cold|warm|chilly))\b'),('weight_change',r'weight|clothes.*(?:loos|tight)'),
  ('bowel_change',r'constipat|bowel|diarrh|hard stool'),('palpitations',r'palpitat|heart.*(?:rac|pound|beat)'),
  ('concentration',r'concentrat|mental fog|thinking clearly'),('tremor',r'tremor|shak(?:e|y|ing).*hand|hand.*shak'),
  ('sleep_change',r'sleep|insomnia'),('intercurrent_illness',r'recent illness|separate illness|intercurrent illness|recently been (?:sick|ill)|\b(?:had|have|caught) a cold\b')),
 'new-thyroid','Adult thyroid-marker assessment','Generate thyroid-marker assessment','Fatigue and feeling generally unwell',
 'Overlapping fictional thyroid feedback and illness-associated conversion marker patterns; paired TSH, free T4 and free T3.',
 (('Thyroid antibodies / uptake / ultrasound / pituitary imaging','Etiologic and imaging studies are not modeled; available marker results are fictional.'),
 ('Full chemistry / CBC / ECG / neuropsychological testing','Only a scoped thyroid marker panel and limited examinations/history are modeled. No independent neurological diagnosis or treatment.')))
NUTRITION=MarkerFamily(nutrition_population.VERSION,nutrition_population,nutrition_clinical,nutrition_evidence,
 (nutrition_pathology.B12,nutrition_pathology.FOLATE,nutrition_pathology.IRON,nutrition_pathology.RENAL),
 {'haemoglobin':'g/L','mcv':'fL','red_cells':'10*12/L','haematocrit':'%','mch':'pg','mchc':'g/L','white_cells':'10*9/L','platelets':'10*9/L','ferritin':'ug/L',
  'serum_b12':'pmol/L','serum_folate':'nmol/L','mma':'umol/L','homocysteine':'umol/L','creatinine':'umol/L','pallor_observed':None,'sensation_reduced':None,'gait_unsteady':None},
 ('pallor_observed','sensation_reduced','gait_unsteady'),('general','neuro_sensation_gait'),
 (('paresthesia',r'tingl|numb|pins and needles|paresthes|paraesthes'),('imbalance',r'imbalance|unsteady|balance|stagger|difficulty walking'),
  ('concentration',r'concentrat|mental fog|thinking clearly'),('tongue_discomfort',r'tongue.*(?:sore|pain)|sore tongue')),
 'new-nutrition','Adult nutritional-marker assessment','Generate nutritional and neurological assessment','Feeling unlike usual self',
 'Overlapping fictional B12, folate, iron and renal-marker confounding, with consistent CBC and limited written sensation/gait assessment.',
 (('Vitamin deficiency origin / malabsorption / antibodies','No specific dietary or absorption etiology, immune disease, medication effects or treatment modeled.'),
  ('MRI / EMG / full neurological localization / measured GFR','Written sensation and gait observations are limited fictional findings. No anatomical imaging, measured nerve conduction, true GFR or independent neurological diagnosis.')),
 reused_panels=frozenset({'cbc','ferritin'}),exam_labels={'neuro_sensation_gait':'Sensation and gait examination'})

def build_registry(families):
    versions={};routes=set();panels=set();diagnoses=set();units={};shared={};new_exams=set()
    for family in families:
        if not isinstance(family,MarkerFamily):raise ValueError("invalid marker family registration")
        owned=set(family.clinical.PANELS)-family.reused_panels
        if family.version in versions or family.route in routes or panels&owned or owned&set(shared) or panels&family.reused_panels or diagnoses&set(family.clinical.DIAGNOSES) or new_exams&set(family.exam_labels):
            raise ValueError('duplicate or invalid marker family registration')
        if any(k in units and units[k]!=unit for k,unit in family.units.items()):raise ValueError('conflicting marker-family state unit')
        for key in family.reused_panels:
            spec=family.clinical.PANELS[key]
            if key in shared and shared[key]!=spec:raise ValueError("shared panel metadata mismatch")
            shared[key]=spec
        versions[family.version]=family;routes.add(family.route);panels.update(owned);diagnoses.update(family.clinical.DIAGNOSES);units.update(family.units);new_exams.update(family.exam_labels)
    return MappingProxyType(versions)

FAMILIES=build_registry((THYROID,NUTRITION))


def family_for(version):return FAMILIES.get(version) if type(version) is str else None

def family_for_panel(panel):
    return _PANEL_FAMILIES.get(panel) if type(panel) is str else None

_PANEL_FAMILIES=MappingProxyType({panel:family for family in FAMILIES.values() for panel in family.clinical.PANELS if panel not in family.reused_panels})

DIAGNOSES=MappingProxyType({d:label for family in FAMILIES.values() for d,label in family.clinical.DIAGNOSES.items()})
PANELS=MappingProxyType({d:spec for family in FAMILIES.values() for d,spec in family.clinical.PANELS.items() if d not in family.reused_panels})
REUSED_PANELS=MappingProxyType({d:family.clinical.PANELS[d] for family in FAMILIES.values() for d in family.reused_panels})
EXAM_LABELS=MappingProxyType({d:label for family in FAMILIES.values() for d,label in family.exam_labels.items()})
STATE_UNITS=MappingProxyType({'state.'+k:v for family in FAMILIES.values() for k,v in family.units.items()})
STATE_CATEGORIES=MappingProxyType({'state.'+k:{'present','absent'} for family in FAMILIES.values() for k in family.qualitative})
