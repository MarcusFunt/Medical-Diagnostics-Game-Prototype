"""Registration contract for newly added fictional marker-based families.

Legacy versions retain their existing specialized and pinned implementation.
Future marker families can describe their population, observations, panels,
capabilities and rubric here instead of adding independent version switches.
"""
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping
import csf_population
import csf_clinical
import csf_evidence
import autoimmune_population
import autoimmune_clinical
import autoimmune_evidence
import autoimmune_pathology
import thyroid_population
import thyroid_pathology
import thyroid_clinical
import thyroid_evidence
import nutrition_population
import nutrition_pathology
import nutrition_clinical
import nutrition_evidence
import whole_body_population
import whole_body_clinical
import whole_body_evidence
import whole_body_catalogue_v18 as whole_body_catalogue

# The questions a whole-body patient can answer beyond the standard seventeen.
# Each one resolves against the body, so none of them is ever "I'm not sure".
WHOLE_BODY_TOPICS=[
 ('nausea',r'nausea|nauseous|sick to (?:your|the )?stomach|feeling sick|vomit'),
 ('confusion',r'confus|muddl|disorient|mental fog|thinking clearly'),
 ('dizziness',r'dizz|light.?headed|faint|vertigo'),
 ('palpitations',r'palpitat|heart.*(?:rac|pound|beat|flutter)'),
 ('itch',r'itch|prurit|scratch'),
 ('numbness',r'tingl|numb|pins and needles|paresthes|paraesthes|sensation in (?:your |the )?(?:feet|hands)'),
 ('jaundice',r'jaundic|yellow(?:ish|ing)?.{0,20}(?:eye|skin)|(?:eye|skin).{0,20}yellow'),
 ('dark_urine',r'dark(?:er)? (?:colou?r(?:ed)? )?(?:urine|pee)|(?:urine|pee).{0,30}dark'),
 ('pale_stool',r'pale(?:r)? (?:stool|faeces|feces|poo)|(?:stool|faeces|feces|poo).{0,30}pale'),
 ('swelling',r'swell|oedema|edema|ankle|puffy'),
 ('salt_craving',r'salt.*crav|crav.*salt|salty food'),
 ('weight_change',r'weight|clothes.*(?:loos|tight)'),
 ('cold_intolerance',r'cold intoleran|feel(?:ing)? the cold|too cold|chilly'),
 ('heat_intolerance',r'heat intoleran|feel(?:ing)? the heat|too hot|sweating more'),
 ('abdominal_discomfort',r'(?:tummy|abdom|belly|stomach).{0,20}(?:pain|ache|discomfort|tender)|pain.{0,20}(?:tummy|abdom|belly)'),
]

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
    # A family may serve a wider age range than the original authored cases,
    # and may report findings in its own category set rather than present or
    # absent. A family whose released measurements carry their own observation
    # code can be graded from the code instead of a display label.
    age_range:tuple[int,int]=(30,68)
    categories:Mapping=field(default_factory=dict)
    coded_panels:frozenset[str]=frozenset()
    qualitative_panels:Mapping=field(default_factory=dict)
    # A family whose patient is stored with the saved game is verified against
    # the stored values rather than recomputed, so a change to the underlying
    # model cannot invalidate a save that is already under way.
    stored_values:bool=False
    # A family whose catalogue already names every condition it can produce
    # offers that catalogue alone. Merging the original nine labels in beside it
    # listed iron deficiency anaemia and community-acquired pneumonia twice, and
    # put "Heart failure" next to "Systolic heart failure".
    own_catalogue:bool=False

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
        if (type(self.age_range) is not tuple or len(self.age_range)!=2
                or not 18<=self.age_range[0]<=self.age_range[1]<=95
                or not set(self.categories)<=set(self.units)
                or any(self.units[k] is not None or not isinstance(v,frozenset) or not v
                       or any(type(x) is not str for x in v) for k,v in self.categories.items())
                or not self.coded_panels<=set(self.clinical.PANELS)
                or not set(self.qualitative_panels)<=set(self.clinical.PANELS)
                or any(k not in self.categories for rows in self.qualitative_panels.values() for k,_ in rows)):
            raise ValueError("invalid family age, category or coded-panel declaration")
        object.__setattr__(self,'units',MappingProxyType(dict(self.units)))
        object.__setattr__(self,'exam_labels',MappingProxyType(dict(self.exam_labels)))
        object.__setattr__(self,'categories',MappingProxyType(dict(self.categories)))
        object.__setattr__(self,'qualitative_panels',MappingProxyType(dict(self.qualitative_panels)))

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

WHOLE_BODY=MarkerFamily(whole_body_population.VERSION,whole_body_population,whole_body_clinical,whole_body_evidence,
 tuple(whole_body_catalogue.DIAGNOSES),dict(whole_body_clinical.UNITS),tuple(whole_body_clinical.CATEGORY_KEYS),
 whole_body_clinical.EXAMS,tuple(WHOLE_BODY_TOPICS),
 'new-whole-body','Adult whole-body assessment','Generate whole-body assessment',
 'Feeling unwell, cause not yet established',
 'One simulated body produces every result, finding and answer, so an irrelevant investigation reads normal instead of being absent and no test is a free clue.',
 (('Imaging, electrocardiography, histology and microbiology',
   'Not derived from the body model and therefore not offered at all, rather than offered and answered with "not modeled".'),
  ('Treatment, response to treatment and disease course within the encounter',
   'The body is evaluated at one point in clinical time from each mechanism\'s own duration. Internally consistent; not clinically validated.')),
 exam_labels=dict(whole_body_clinical.EXAM_LABELS),age_range=whole_body_population.AGE_RANGE,
 categories=dict(whole_body_clinical.CATEGORIES),coded_panels=whole_body_clinical.CODED_PANELS,
 qualitative_panels=dict(whole_body_clinical.QUALITATIVE_PANELS),stored_values=True,own_catalogue=True)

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

AUTOIMMUNE=MarkerFamily(autoimmune_population.VERSION,autoimmune_population,autoimmune_clinical,autoimmune_evidence,
 tuple(autoimmune_clinical.DIAGNOSES),
 autoimmune_clinical.UNITS,tuple(autoimmune_clinical.CATEGORY_KEYS),autoimmune_clinical.EXAMS,
 (("autoimmune_features",r"(?:joint stiffness|dry eyes|dry mouth|blisters|eyelid droop|muscle weakness|vision change)"),),
 "new-autoimmune-serology","Adult autoimmune serology assessment","Generate autoimmune serology assessment",
 "Feeling unwell, cause not yet established",
 "Cross-specialty antibody testing with shared organ observations, serum and CSF specimens, and unresolved patterns.",
 (("Biopsy, imaging, serial serology and treatment","Not modeled in this assessment. Antibodies alone do not establish diagnosis."),),
 exam_labels=autoimmune_clinical.EXAM_LABELS,age_range=autoimmune_population.AGE_RANGE,
 categories=autoimmune_clinical.CATEGORIES,coded_panels=autoimmune_clinical.CODED_PANELS,
 qualitative_panels=autoimmune_clinical.QUALITATIVE_PANELS,stored_values=True,own_catalogue=True)
CSF=MarkerFamily(csf_population.VERSION,csf_population,csf_clinical,csf_evidence,
 tuple(csf_clinical.DIAGNOSES),csf_clinical.UNITS,tuple(csf_clinical.CATEGORIES),csf_clinical.EXAMS,
 (("csf_symptoms","headache|light sensitivity|neck stiffness|vision change|weak legs"),),
 "new-csf-assessment","Adult cerebrospinal fluid assessment","Generate cerebrospinal fluid assessment",
 "Headache or neurological symptoms, cause not established",
 "Neurological symptoms and CSF investigation patterns with paired serum measurements.",
 (("Imaging, treatment and full microbiology","Not simulated. CSF results cannot independently establish a cause."),),
 exam_labels=csf_clinical.EXAM_LABELS,age_range=csf_population.AGE_RANGE,
 categories=csf_clinical.CATEGORIES,coded_panels=csf_clinical.CODED_PANELS,
 qualitative_panels=csf_clinical.QUALITATIVE_PANELS,stored_values=True,own_catalogue=True)
FAMILIES=build_registry((THYROID,NUTRITION,WHOLE_BODY,AUTOIMMUNE,CSF))


def family_for(version):return FAMILIES.get(version) if type(version) is str else None

def family_for_panel(panel):
    return _PANEL_FAMILIES.get(panel) if type(panel) is str else None

_PANEL_FAMILIES=MappingProxyType({panel:family for family in FAMILIES.values() for panel in family.clinical.PANELS if panel not in family.reused_panels})

DIAGNOSES=MappingProxyType({d:label for family in FAMILIES.values() for d,label in family.clinical.DIAGNOSES.items()})
PANELS=MappingProxyType({d:spec for family in FAMILIES.values() for d,spec in family.clinical.PANELS.items() if d not in family.reused_panels})
REUSED_PANELS=MappingProxyType({d:family.clinical.PANELS[d] for family in FAMILIES.values() for d in family.reused_panels})
EXAM_LABELS=MappingProxyType({d:label for family in FAMILIES.values() for d,label in family.exam_labels.items()})
STATE_UNITS=MappingProxyType({'state.'+k:v for family in FAMILIES.values() for k,v in family.units.items()})
STATE_CATEGORIES=MappingProxyType({'state.'+k:set(family.categories.get(k,('present','absent'))) for family in FAMILIES.values() for k in family.qualitative})
