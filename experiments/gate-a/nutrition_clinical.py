"""Fictional nutritional assessment using shared CBC definitions and scoped metabolite markers."""
import nutrition_pathology as mechanism
import nutrition_evidence as evidence
from clinical_shared_panels import CBC,FERRITIN
from marker_rubric import MarkerRubric
RUBRIC='adult-nutrition-rubric-v1';BROAD='nutritional_marker_unspecified'
DIAGNOSES={mechanism.B12:'Cobalamin (B12) deficit marker pattern',mechanism.FOLATE:'Folate deficit marker pattern',mechanism.IRON:'Iron store deficit (with or without anaemia)',mechanism.RENAL:'Renal-marker clearance confound',BROAD:'Nutritional marker abnormality, contributor unresolved'}
PANELS={'cbc':{'label':'Full blood count','delay_ms':900000},'ferritin':{'label':'Serum ferritin','delay_ms':3600000},
 evidence.VITAMIN_PANEL:{'label':evidence.VITAMIN_LABEL,'delay_ms':3600000},evidence.FUNCTIONAL_PANEL:{'label':evidence.FUNCTIONAL_LABEL,'delay_ms':7200000}}
MEASURES={'cbc':CBC,'ferritin':FERRITIN,evidence.VITAMIN_PANEL:(('serum_b12','Vitamin B12','pmol/L','Assay-dependent illustrative marker'),('serum_folate','Folate','nmol/L','Assay-dependent illustrative marker')),
 evidence.FUNCTIONAL_PANEL:(('mma','Methylmalonic acid','µmol/L','Context-dependent illustrative marker'),('homocysteine','Homocysteine','µmol/L','Context-dependent illustrative marker'),('creatinine','Creatinine','µmol/L','Context-dependent illustrative marker'))}
METHODS={'cbc':'authored-nutritional-cbc/1','ferritin':'authored-nutritional-ferritin/1',evidence.VITAMIN_PANEL:'authored-nutritional-vitamins/1',evidence.FUNCTIONAL_PANEL:'authored-nutritional-functional-markers/1'}
NOTES={'cbc':'One authored marrow and iron reserve determines the CBC; B12/folate and iron effects on MCV may offset. Normal CBC does not exclude modeled nutrient-marker abnormalities.',
 'ferritin':'Authored iron-store and ineffective-marrow context marker, not a calibrated total stores measurement.',evidence.VITAMIN_PANEL:'Authored vitamin markers; serum values alone do not establish an etiology or neurological diagnosis.',
 evidence.FUNCTIONAL_PANEL:'MMA and homocysteine are influenced by both the modeled nutrient and clearance components. Creatinine is a context proxy, not a validated GFR. No analyzer calibration.'}
PATHWAYS={mechanism.B12:(('compatible temporally paired lower B12 and higher MMA markers',frozenset({'compatible_cobalamin_pair'})),),
 mechanism.FOLATE:(('compatible temporally paired lower folate and higher homocysteine markers',frozenset({'compatible_folate_pair'})),),
 mechanism.IRON:(('low fictional ferritin marker',frozenset({'low_ferritin_marker'})),),
 mechanism.RENAL:(('compatible higher creatinine and functional-marker context',frozenset({'compatible_renal_context'})),),
 BROAD:(('compatible released nutritional or functional marker abnormality',frozenset({'low_b12_marker','low_folate_marker','low_ferritin_marker','higher_mma_marker','higher_hcy_marker'})),),
 'anemia_unspecified':(('low fictional haemoglobin marker',frozenset({'low_hb_marker'})),),
 'iron_deficiency_anemia':(('low fictional haemoglobin marker',frozenset({'low_hb_marker'})),('low fictional ferritin marker',frozenset({'low_ferritin_marker'})))}
MARKER_RUBRIC=MarkerRubric(RUBRIC,PATHWAYS,frozenset({BROAD,'anemia_unspecified','iron_deficiency_anemia'}),frozenset(PANELS))
SOURCES=[{'title':'Cobalamin and folate metabolite markers','url':'https://pubmed.ncbi.nlm.nih.gov/8154512/'},
 {'title':'Neurological symptoms without anaemia or macrocytosis','url':'https://pubmed.ncbi.nlm.nih.gov/3374544/'},
 {'title':'MCV in concurrent B12 and iron deficiencies','url':'https://pubmed.ncbi.nlm.nih.gov/25886860/'},
 {'title':'Cobalamin deficiency and iron reserve masking','url':'https://pubmed.ncbi.nlm.nih.gov/25825568/'},
 {'title':'Renal confounding of homocysteine and MMA','url':'https://pubmed.ncbi.nlm.nih.gov/17311508/'},
 {'title':'NHANES B12, MMA and functional findings','url':'https://pubmed.ncbi.nlm.nih.gov/32043474/'}]

def diagnoses(model):return list(model['pathologies'])

def grade(play,submission,catalog):
 model=play['_private_case']['clinical_model'];truth=set(diagnoses(model))
 explanation=[]
 if mechanism.B12 in truth:explanation.append('An authored B12 deficit reduces the shared marrow reserve and raises modeled MMA and homocysteine. Neurological susceptibility varies independently.')
 if mechanism.FOLATE in truth:explanation.append('An authored folate deficit contributes to the same marrow bottleneck and homocysteine, not the direct MMA component.')
 if mechanism.IRON in truth:explanation.append('The independent iron-store deficit lowers mean cell volume and can offset the opposing nutrient-related macrocytic tendency.')
 if mechanism.RENAL in truth:explanation.append('The independent clearance proxy elevates creatinine and functional markers without requiring a serum vitamin deficiency.')
 explanation.append('CBC, symptoms and metabolite concentrations overlap. None establishes a real etiology or neurological diagnosis.')
 return MARKER_RUBRIC.grade(play,submission,catalog,truth,lambda items:evidence.evidence_roles(items,model['sex']),explanation,
  {'scope':'Fictional case only; written reasoning recorded but not automatically assessed.', 'cause':'No dietary or absorption etiology, immune studies, actual GFR, nerve conduction, MRI, neurological syndrome diagnosis, treatment or dose modeled.',
   'interpretation':'Marker gates and paired-source interval are synthetic teaching constraints, not clinical thresholds.'},SOURCES)

def _value(values,key):
 import patient_state as patient
 record=values.get('state.'+key)
 if not isinstance(record,dict) or record.get('status')!='known' or record.get('owner')!=patient.OWNER or record.get('unit')!=patient.UNITS['state.'+key]:raise ValueError('unavailable nutritional observation')
 return record['value']

def vitals(values):
 return {'temperature_c':_value(values,'temperature'),'respiratory_rate':_value(values,'respiratory_rate'),'spo2_percent':_value(values,'oxygen_saturation'),
  'heart_rate':_value(values,'heart_rate'),'blood_pressure':f'{_value(values,"systolic_pressure")}/{_value(values,"diastolic_pressure")}'}

def examine(values,exam_id):
 if exam_id=='general':return {'findings':['Mild pallor is observed.' if _value(values,'pallor_observed')=='present' else 'No definite pallor observed.'],'vitals':vitals(values)},[]
 if exam_id=='neuro_sensation_gait':
  return {'findings':['Reduced distal light-touch sensation is observed.' if _value(values,'sensation_reduced')=='present' else 'No definite distal light-touch deficit is observed.',
    'Tandem gait appears somewhat unsteady.' if _value(values,'gait_unsteady')=='present' else 'No definite unsteadiness on the modeled gait observation.',
    'Limited fictional written examination. Reflexes, detailed proprioception, localization, nerve conduction and imaging are not modeled.']},[]
 raise ValueError('unavailable nutritional examination')

def report(model,values,panel,annotate,*,measured_body=None):
 import clinical_laboratory as lab
 if panel not in PANELS:raise ValueError('unavailable nutritional investigation')
 body=lab.measure(values,model['sex'],annotate=annotate,panel=panel,model_version=model['version']) if measured_body is None else measured_body
 roles=evidence.evidence_roles([{'kind':'investigation','label':PANELS[panel]['label'],'body':body,'source_ms':0}],model['sex'])
 supports=[d for d,checks in PATHWAYS.items() if all(roles&required for _,required in checks)]
 return body,supports

def knowledge_topic(answers,topic):return topic,answers.get(topic,answers['unknown']),[]
