"""Focused fictional thyroid assessment: state-bound observations and marker rubric."""
import thyroid_pathology as mechanism
import thyroid_evidence as evidence
from marker_rubric import MarkerRubric

RUBRIC='adult-thyroid-rubric-v1'
BROAD_LOW='thyroid_low_marker_unspecified'
BROAD_HIGH='thyroid_high_marker_unspecified'
DIAGNOSES={mechanism.PRIMARY:'Primary-like thyroid reserve deficit pattern',mechanism.CENTRAL:'Central-like thyroid drive deficit pattern',
 mechanism.EXCESS:'Thyroid hormone excess pattern, origin unspecified',mechanism.ILLNESS:'Illness-associated thyroid conversion pattern',
 BROAD_LOW:'Low thyroid marker pattern, contributor unresolved',BROAD_HIGH:'High thyroid marker pattern, contributor unresolved'}
PANELS={evidence.PANEL:{'label':evidence.LABEL,'delay_ms':3600000}}
MEASURES={evidence.PANEL:(('tsh','TSH','mIU/L','Assay-dependent illustrative marker'),('free_t4','Free T4','pmol/L','Assay-dependent illustrative marker'),('free_t3','Free T3','pmol/L','Assay-dependent illustrative marker'))}
METHODS={evidence.PANEL:'authored-thyroid-function/1'}
NOTES={evidence.PANEL:'Authored TSH/free-T4/free-T3 markers, not analyzer-calibrated. No assay interference, time-of-day, dynamic testing or etiologic diagnosis modeled.'}
PATHWAYS={mechanism.PRIMARY:(('low fictional free-T4 and higher paired TSH marker',frozenset({'primary_like_panel'})),),
 mechanism.CENTRAL:(('low fictional free-T4 and lower/non-raised paired TSH marker',frozenset({'central_like_panel'})),),
 mechanism.EXCESS:(('higher fictional thyroid marker and lower paired TSH',frozenset({'excess_like_panel'})),),
 mechanism.ILLNESS:(('compatible lower free-T3 relative to other markers',frozenset({'low_conversion_panel'})),('compatible reported concurrent illness',frozenset({'illness_context'}))),
 BROAD_LOW:(('low fictional free-T4 marker',frozenset({'low_ft4_marker'})),),BROAD_HIGH:(('high fictional hormone marker',frozenset({'high_hormone_marker'})),)}
MARKER_RUBRIC=MarkerRubric(RUBRIC,PATHWAYS,frozenset({BROAD_LOW,BROAD_HIGH}),frozenset(PANELS))
SOURCES=[{'title':'Population TSH/free-T4 relationship and variation','url':'https://pubmed.ncbi.nlm.nih.gov/23671314/'},
 {'title':'Adult central hypothyroidism clinical/hormonal patterns','url':'https://pubmed.ncbi.nlm.nih.gov/14713273/'},
 {'title':'Danish population symptom overlap','url':'https://pubmed.ncbi.nlm.nih.gov/33872585/'},
 {'title':'Hyperthyroidism variable symptoms and signs','url':'https://pubmed.ncbi.nlm.nih.gov/20392869/'},
 {'title':'Thyroid hormone levels and heart rate','url':'https://pubmed.ncbi.nlm.nih.gov/23339744/'},
 {'title':'Thyroid markers during hospitalization','url':'https://pubmed.ncbi.nlm.nih.gov/3111754/'},
 {'title':'Cognition and thyroid dysfunction pooled analysis','url':'https://pubmed.ncbi.nlm.nih.gov/34491268/'}]

def diagnoses(model):return list(model['pathologies'])

def grade(play,submission,catalog):
    truth=set(diagnoses(play['_private_case']['clinical_model']))
    summaries={mechanism.PRIMARY:'An authored primary reserve deficit reduces circulating marker output while the modeled intact feedback response rises.',
      mechanism.CENTRAL:'An authored central drive deficit reduces marker output and attenuates the feedback response.',
      mechanism.EXCESS:'An authored excess component raises circulating markers and suppresses the linked feedback proxy; the specific cause is not simulated.',
      mechanism.ILLNESS:'Independent illness-related variation reduces the peripheral conversion proxy and can modify the other marker patterns.'}
    explanation=[summaries[k] for k in DIAGNOSES if k in truth]
    explanation.append('These authored patterns overlap, especially in milder cases and during illness; compatible markers do not identify a clinical cause.')
    return MARKER_RUBRIC.grade(play,submission,catalog,truth,evidence.evidence_roles,explanation,
      {'scope':'Fictional marker assessment. Free-text reasoning is recorded but not automatically assessed.',
       'cause':'No thyroid autoantibodies, imaging, assay interference, medication effects, pituitary etiology, crisis or treatment modeled.',
       'interpretation':'Concentration symptoms and physiological findings are nonspecific. Conflicting released marker patterns withhold specific origin credit.'},SOURCES)

def _value(values,key):
    import patient_state as patient
    record=values.get('state.'+key)
    if not isinstance(record,dict) or record.get('status')!='known' or record.get('owner')!=patient.OWNER or record.get('unit')!=patient.UNITS['state.'+key]:raise ValueError('unavailable thyroid observation')
    return record['value']

def vitals(values):
    return {'temperature_c':_value(values,'temperature'),'respiratory_rate':_value(values,'respiratory_rate'),
      'spo2_percent':_value(values,'oxygen_saturation'),'heart_rate':_value(values,'heart_rate'),
      'blood_pressure':f'{_value(values,"systolic_pressure")}/{_value(values,"diastolic_pressure")}'}

def examine(values,exam_id):
    if exam_id=='general':
        tremor=_value(values,'observed_tremor')=='present';slow=_value(values,'slowed_responses')=='present'
        return {'findings':['A fine hand tremor is observed.' if tremor else 'No definite hand tremor observed.',
             'Responses appear somewhat slowed.' if slow else 'No definite slowing of responses observed.'],'vitals':vitals(values)},[]
    if exam_id=='cardiovascular':
        return {'findings':[f'Observed resting pulse {_value(values,"heart_rate")} /min.','Rhythm assessment, ECG and cardiac anatomy are not modeled for this encounter.']},[]
    raise ValueError('unavailable thyroid examination')

def report(model,values,panel,annotate,*,measured_body=None):
    import clinical_laboratory as lab
    if panel not in PANELS:raise ValueError('unavailable thyroid investigation')
    body=lab.measure(values,model['sex'],annotate=annotate,panel=panel,model_version=model['version']) if measured_body is None else measured_body
    roles=evidence.evidence_roles([{'kind':'investigation','label':PANELS[panel]['label'],'body':body,'source_ms':0}])
    supports=[d for d,checks in PATHWAYS.items() if all(roles&required for _,required in checks)]
    return body,supports

def knowledge_topic(answers,topic):
    # No symptom alone is etiologic evidence. Marker rubric combines reported
    # context with released laboratory observations when assessing concurrence.
    return topic,answers.get(topic,answers['unknown']),[]
