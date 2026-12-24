"""Registration contract for newly added fictional marker-based families.

Legacy versions retain their existing specialized and pinned implementation.
Future marker families can describe their population, observations, panels,
capabilities and rubric here instead of adding independent version switches.
"""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping
import thyroid_population
import thyroid_pathology
import thyroid_clinical
import thyroid_evidence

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

    def __post_init__(self):
        if self.version!=self.population.VERSION or len(set(self.condition_ids))!=len(self.condition_ids) or not set(self.condition_ids)<=set(self.clinical.DIAGNOSES):raise ValueError('invalid family identity')
        if set(self.clinical.PANELS)!=set(self.clinical.MEASURES) or set(self.clinical.PANELS)!=set(self.clinical.METHODS) or set(self.clinical.PANELS)!=set(self.clinical.NOTES):raise ValueError('incomplete family panel contract')
        required_keys={k for specs in self.clinical.MEASURES.values() for k,_,_,_ in specs}
        if any(self.units.get(k)!=unit for specs in self.clinical.MEASURES.values() for k,_,unit,_ in specs):raise ValueError("marker panel/state unit mismatch")
        if not required_keys<=set(self.units) or not set(self.qualitative)<=set(self.units) or any(self.units[k] is not None for k in self.qualitative):raise ValueError('invalid marker family state contract')
        if len(set(self.exams))!=len(self.exams) or len({name for name,_ in self.topics})!=len(self.topics):raise ValueError('duplicate family examination or topic')
        object.__setattr__(self,'units',MappingProxyType(dict(self.units)))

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
def build_registry(families):
    versions={};routes=set();panels=set();diagnoses=set();units={}
    for family in families:
        if not isinstance(family,MarkerFamily) or family.version in versions or family.route in routes or panels&set(family.clinical.PANELS) or diagnoses&set(family.clinical.DIAGNOSES):
            raise ValueError('duplicate or invalid marker family registration')
        if any(k in units and units[k]!=unit for k,unit in family.units.items()):raise ValueError('conflicting marker-family state unit')
        versions[family.version]=family;routes.add(family.route);panels.update(family.clinical.PANELS);diagnoses.update(family.clinical.DIAGNOSES);units.update(family.units)
    return MappingProxyType(versions)

FAMILIES=build_registry((THYROID,))


def family_for(version):return FAMILIES.get(version) if type(version) is str else None

def family_for_panel(panel):
    return _PANEL_FAMILIES.get(panel) if type(panel) is str else None

_PANEL_FAMILIES=MappingProxyType({panel:family for family in FAMILIES.values() for panel in family.clinical.PANELS})

DIAGNOSES=MappingProxyType({d:label for family in FAMILIES.values() for d,label in family.clinical.DIAGNOSES.items()})
PANELS=MappingProxyType({d:spec for family in FAMILIES.values() for d,spec in family.clinical.PANELS.items()})
STATE_UNITS=MappingProxyType({'state.'+k:v for family in FAMILIES.values() for k,v in family.units.items()})
STATE_CATEGORIES=MappingProxyType({'state.'+k:{'present','absent'} for family in FAMILIES.values() for k in family.qualitative})
