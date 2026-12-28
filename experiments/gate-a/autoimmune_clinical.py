"""Orderable serology panels, organ context and evidence-aware fictional grading."""
from types import MappingProxyType
import autoimmune_catalog as catalog
import autoimmune_pathology as immune
import autoimmune_population as population
import autoimmune_evidence as evidence
from marker_rubric import MarkerRubric

PREFIX="ai_"
RUBRIC="adult-autoimmune-serology-rubric/1"
DIAGNOSES={ident:label for ident,label,*_ in immune.ROWS if immune.diagnosis_id(ident)==ident}
DIAGNOSES.update({"lupus":"Lupus-associated pattern","ra":"Inflammatory arthritis antibody pattern",
 "ssc_centromere":"Systemic sclerosis-associated pattern","antisynthetase":"Antisynthetase-associated pattern",
 "mi2":"Dermatomyositis-associated pattern","srp":"Immune-mediated necrotizing myopathy pattern",
 "aps":"Antiphospholipid-associated thrombosis pattern","islet":"Islet-autoantibody-associated glucose pattern",
 "coeliac":"Coeliac-associated serology pattern","gastric":"Autoimmune gastric-associated deficiency pattern",
 "aih":"Autoimmune-hepatitis-associated pattern","pbc":"Autoimmune cholestatic pattern",
 "membranous":"Membranous-associated nephrotic pattern","mg":"Neuromuscular-junction-associated weakness pattern"})
DIAGNOSES[immune.UNRESOLVED]="Immune-associated presentation, cause unresolved"
DIAGNOSES=MappingProxyType(DIAGNOSES)
EXAM_LABELS={"immune_focused_exam":"Focused immune examination"}
EXAMS=("general","immune_focused_exam")
CATEGORY_KEYS={PREFIX+k:k for k in catalog.ALL_KEYS}
CATEGORY_KEYS[PREFIX+"exam_pattern"]="exam_pattern"
UNITS={k:None for k in CATEGORY_KEYS}
UNITS.update({PREFIX+k:unit for k,(_,unit) in population.CONTEXT.items()})
UNITS.update({PREFIX+"ana_titre":"1",PREFIX+"total_iga":"g/L",PREFIX+"ctx_ck":"U/L"})
CATEGORIES={k:catalog.RESULTS for k in CATEGORY_KEYS if k!=PREFIX+"exam_pattern"}
CATEGORIES[PREFIX+"exam_pattern"]=frozenset(immune.SIGNS)
QUALITATIVE_PANELS={}
MEASURES={}
PANELS={}
METHODS={}
NOTES={}
for name,(label,keys) in catalog.PANELS.items():
    panel=PREFIX+name
    rows=[]
    if "ana" in keys: rows.append((PREFIX+"ana_titre","ANA IFA reciprocal titre","1","0 indicates no positive titre"))
    if name=="coeliac": rows.append((PREFIX+"total_iga","Total IgA","g/L","Assay dependent"))
    MEASURES[panel]=tuple(rows)
    QUALITATIVE_PANELS[panel]=tuple((PREFIX+k,
        catalog.LABELS[k[4:]]+" (CSF)" if k.startswith("csf_") else catalog.LABELS[k]) for k in keys)
    PANELS[panel]={"label":label,"delay_ms":86400000}
    METHODS[panel]="fictional-serology-"+name+"/1"
    NOTES[panel]=("Qualitative simulated result. Assays and cutoffs vary by laboratory. "
                  "A positive result alone does not establish a diagnosis.")
    if name=="aps_function":
        NOTES[panel]+=" Lupus anticoagulant is a functional coagulation assessment, not an antibody concentration. Persistence and anticoagulant interference are not modeled."
    if name=="neural_csf":
        NOTES[panel]+=" CSF and serum are separate simulated specimens. This panel is illustrative and does not imply all targets are routinely tested in CSF."
    if name=="coeliac":
        NOTES[panel]+=" Interpret IgA serology alongside total IgA and gluten exposure. Dietary changes are not modeled."
context_rows=tuple((PREFIX+k,label,unit,"Illustrative, context dependent") for k,label,unit in (
 ("ctx_haemoglobin","Haemoglobin","g/L"),("ctx_platelets","Platelet count","10^9/L"),
 ("ctx_crp","C-reactive protein","mg/L"),("ctx_creatinine","Creatinine","umol/L"),
 ("ctx_albumin","Albumin","g/L"),("ctx_alt","ALT","U/L"),("ctx_alp","Alkaline phosphatase","U/L"),
 ("ctx_glucose","Glucose","mmol/L"),("ctx_tsh","TSH","mIU/L"),("ctx_ft4","Free T4","pmol/L"),
 ("ctx_acr","Urine albumin/creatinine ratio","mg/mmol"),("ctx_ck","Creatine kinase","U/L")))
context_panel=PREFIX+"organ_context"
MEASURES[context_panel]=context_rows
PANELS[context_panel]={"label":"Immune assessment organ context","delay_ms":3600000}
METHODS[context_panel]="fictional-immune-organ-context/1"
NOTES[context_panel]="Shared whole-body estimates with an illustrative muscle-injury CK proxy. Not a validated clinical assay."
CODED_PANELS=frozenset(PANELS)
PANELS=MappingProxyType(PANELS)
PATHWAYS={}
for ident,_,organ,anchor,_ in immune.ROWS:
    key=immune.diagnosis_id(ident)
    if key not in PATHWAYS:PATHWAYS[key]=[set(),set()]
    PATHWAYS[key][0].add("sign:"+organ)
    PATHWAYS[key][1].add("ab:"+anchor)
PATHWAYS={key:(("compatible focused examination",frozenset(signs)),
               ("associated positive assay",frozenset(antibodies)))
          for key,(signs,antibodies) in PATHWAYS.items()}
PATHWAYS[immune.UNRESOLVED]=(("nonspecific examination",frozenset("sign:"+k for k in immune.SIGNS)),)
MARKER_RUBRIC=MarkerRubric(RUBRIC,PATHWAYS,frozenset(),frozenset({context_panel}))
SOURCES=[{"title":"ARUP systemic autoimmune rheumatic disease testing","url":"https://arupconsult.com/content/connective-tissue-diseases"},
 {"title":"ARUP autoimmune thyroiditis","url":"https://arupconsult.com/content/thyroiditis-autoimmune"},
 {"title":"ARUP celiac disease testing","url":"https://arupconsult.com/content/celiac-disease"},
 {"title":"ARUP autoimmune hepatitis","url":"https://arupconsult.com/content/autoimmune-hepatitis"},
 {"title":"ARUP neurologic antibody testing","url":"https://arupconsult.com/content/autoimmune-neurologic-diseases"},
 {"title":"ARUP antiphospholipid testing","url":"https://arupconsult.com/ati/lupus-anticoagulant-reflex-panel"},
 {"title":"ARUP diabetes-associated antibodies","url":"https://arupconsult.com/ati/diabetes-associated-autoantibodies"},
 {"title":"ARUP myositis antibodies","url":"https://arupconsult.com/ati/extended-myositis-panel"}]

def diagnoses(model):
    p=model["phenotype"]
    return [immune.diagnosis_id(p["id"]) if p["anchor"] else immune.UNRESOLVED]

def grade(play,submission,catalogue):
    return MARKER_RUBRIC.grade(play,submission,catalogue,set(diagnoses(play["_private_case"]["clinical_model"])),
      evidence.evidence_roles,["The fictional examination and released serology are assessed together.",
      "Antibodies can be incidental or absent in immune-mediated disease. Specific diagnoses may need further clinical, imaging or tissue evidence."],
      {"scope":"Qualitative educational assay simulation. Seronegative and incidental-positive presentations remain unresolved.",
       "limitations":"No assay calibration, treatment effects, biopsy, serial persistence or independent diagnostic validation."},SOURCES)

def _value(values,key):
    import patient_state as patient
    record=values.get("state."+PREFIX+key)
    if (not isinstance(record,dict) or record.get("owner")!=patient.OWNER or record.get("status")!="known"
            or record.get("unit")!=patient.UNITS["state."+PREFIX+key]):
        raise ValueError("unavailable immune observation")
    return record["value"]

def vitals(values):
    get=lambda key:_value(values,key)
    return {"temperature_c":get("ctx_temperature"),"respiratory_rate":get("ctx_rr"),
            "spo2_percent":get("ctx_spo2"),"heart_rate":get("ctx_hr"),
            "blood_pressure":str(get("ctx_sbp"))+"/"+str(get("ctx_dbp"))}

def examine(values,exam_id):
    if exam_id not in EXAMS:raise ValueError("unavailable immune examination")
    if exam_id=="general":return {"findings":["General observations recorded."],"vitals":vitals(values)},[]
    return {"findings":[immune.SIGNS[_value(values,"exam_pattern")]]},[]

def knowledge_topic(answers,topic):
    return topic,answers.get(topic,answers["unknown"]),[]

def report(model,values,panel,annotate,*,measured_body=None):
    import clinical_laboratory as lab
    if panel not in PANELS:raise ValueError("unavailable immune investigation")
    body=lab.measure(values,model["sex"],annotate=annotate,panel=panel,model_version=model["version"]) if measured_body is None else measured_body
    roles=evidence.evidence_roles([{"kind":"investigation","label":PANELS[panel]["label"],"source_ms":0,"body":body}])
    supports=[name for name,checks in PATHWAYS.items() if all(roles&required for _,required in checks)]
    return body,supports
