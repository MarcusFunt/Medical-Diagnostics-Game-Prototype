"""CSF investigation contracts and pattern-based assessment."""
from types import MappingProxyType
import csf_physiology as csf
import csf_cases as cases
import csf_evidence as evidence
from marker_rubric import MarkerRubric

PREFIX="csf_"
RUBRIC="adult-csf-pattern-rubric/1"
EXAMS=("general","csf_neuro_exam")
EXAM_LABELS={"csf_neuro_exam":"Focused neurological examination"}
DIAGNOSES={
 "neutrophilic":"Neutrophilic meningeal inflammation pattern",
 "mixed":"Mixed-cell meningeal inflammation pattern",
 "lymphocytic":"Lymphocytic CNS inflammation pattern",
 "intrathecal":"Intrathecal immunoglobulin synthesis pattern",
 "matched":"Matched systemic and CSF band pattern",
 "autoimmune":"Neural-antibody-associated encephalopathy pattern",
 "root":"Nerve-root dysfunction with elevated CSF protein",
 "malignant":"Malignant CSF involvement pattern",
 "blood":"Intrathecal blood pattern",
 "traumatic":"Blood-contaminated CSF sample pattern",
 "pressure":"Raised CSF pressure pattern",
 "nmosd":"AQP4-associated visual pathway pattern",
 "mogad":"MOG-associated visual pathway pattern",
 "unresolved":"CSF presentation, cause unresolved",
}
DIAGNOSES=MappingProxyType(DIAGNOSES)
# Each row gives the state key, display name, unit and illustrative reference.
NUM={
 "wbc":("CSF white cells","cells/uL","0-5 (illustrative)"),
 "neut":("CSF neutrophils, absolute","cells/uL","Context dependent"),
 "lymph":("CSF lymphocytes, absolute","cells/uL","Context dependent"),
 "mono":("CSF mononuclear remainder","cells/uL","Context dependent"),
 "rbc_first":("CSF red cells, first tube","cells/uL","Context dependent"),
 "rbc_final":("CSF red cells, final tube","cells/uL","Context dependent"),
 "protein":("CSF total protein","mg/dL","15-45 (illustrative)"),
 "glucose":("CSF glucose","mmol/L","Interpret with serum glucose"),
 "serum_glucose":("Paired serum glucose","mmol/L","Context dependent"),
 "glucose_ratio":("CSF/serum glucose ratio","1","Context dependent"),
 "lactate":("CSF lactate","mmol/L","1.1-2.4 (illustrative)"),
 "albumin":("CSF albumin","mg/L","Context dependent"),
 "serum_albumin":("Paired serum albumin","g/L","Context dependent"),
 "igg":("CSF IgG","mg/L","Context dependent"),
 "serum_igg":("Paired serum IgG","g/L","Context dependent"),
 "albumin_quotient":("Albumin quotient (x10^-3)","1","Age dependent"),
 "igg_index":("CSF IgG index","1","Assay dependent"),
 "kappa":("CSF kappa free light chains","mg/L","Assay dependent"),
 "serum_kappa":("Paired serum kappa free light chains","mg/L","Assay dependent"),
 "kappa_index":("CSF kappa free light chain index","1","Assay dependent"),
 "opening_pressure":("CSF opening pressure","cmH2O","Context dependent"),
}
TEST_LABELS={
 "hsv1":"HSV-1 molecular result","hsv2":"HSV-2 molecular result","vzv":"VZV molecular result",
 "enterovirus":"Enterovirus molecular result","parechovirus":"Parechovirus molecular result",
 "cmv":"CMV molecular result","pneumococcus":"Pneumococcal molecular result",
 "meningococcus":"Meningococcal molecular result","haemophilus":"H. influenzae molecular result",
 "listeria":"Listeria molecular result","group_b_strep":"Group B streptococcal molecular result",
 "e_coli_k1":"E. coli K1 molecular result","cryptococcal_antigen":"CSF cryptococcal antigen",
 "vdrl":"CSF VDRL","lyme_index":"Paired Lyme antibody index",
 "gram_stain":"CSF Gram stain result","bacterial_culture":"CSF bacterial culture result",
 "nmdar":"CSF NMDA receptor IgG","lgi1":"CSF LGI1 IgG","caspr2":"CSF CASPR2 IgG",
 "gabab":"CSF GABA-B receptor IgG","ampa":"CSF AMPA receptor IgG",
 "serum_nmdar":"Serum NMDA receptor IgG","serum_lgi1":"Serum LGI1 IgG","serum_caspr2":"Serum CASPR2 IgG",
 "serum_gabab":"Serum GABA-B receptor IgG","serum_ampa":"Serum AMPA receptor IgG",
 "serum_aqp4":"Serum aquaporin-4 IgG","serum_mog":"Serum MOG IgG",
 "ocb":"CSF/serum oligoclonal band pattern","cytology":"CSF cytology",
 "flow":"CSF flow cytometry pattern","xanthochromia":"CSF xanthochromia",
}
CAT={k:csf.RESULT for k in (*csf.PATHOGENS,*csf.EXTRA,*csf.NEURAL,*csf.SERUM_NEURAL)}
CAT.update(ocb=csf.PATTERNS,cytology=csf.CYTOLOGY,flow=csf.FLOW,xanthochromia=csf.SPECTRO)
GROUPS={
 "cells":("CSF cell count and differential",("wbc","neut","lymph","mono","rbc_first","rbc_final"),()),
 "chemistry":("CSF chemistry with paired glucose",("protein","glucose","serum_glucose","glucose_ratio","lactate"),()),
 "intrathecal":("CSF and serum immunoglobulin studies",("albumin","serum_albumin","igg","serum_igg","albumin_quotient","igg_index","kappa","serum_kappa","kappa_index"),("ocb",)),
 "pressure":("CSF pressure and pigments",("opening_pressure",),("xanthochromia",)),
 "molecular":("CSF meningitis and encephalitis molecular panel",(),csf.PATHOGENS),
 "infection_markers":("CSF infection-associated markers",(),("cryptococcal_antigen","vdrl","lyme_index")),
 "bacteriology":("CSF bacteriology results",(),("gram_stain","bacterial_culture")),
 "neural":("CSF neural antibodies",(),csf.NEURAL),
 "serum_neural":("Serum neural antibodies",(),csf.SERUM_NEURAL),
 "cytology_panel":("CSF cytology and flow",(),("cytology","flow")),
}
for k in CAT:
    GROUPS["single_"+k]=(TEST_LABELS[k],(),(k,))
for k,(label,unit,ref) in NUM.items():
    GROUPS["single_"+k]=(label,(k,),())
PANELS={}
MEASURES={}
QUALITATIVE_PANELS={}
METHODS={}
NOTES={}
for key,(label,nums,qual) in GROUPS.items():
    panel=PREFIX+key
    PANELS[panel]={"label":label,"delay_ms":86400000 if key in {"molecular","neural","infection_markers","cytology_panel"} or key.startswith("single_") and key[7:] in CAT else 3600000}
    MEASURES[panel]=tuple((PREFIX+k,*NUM[k]) for k in nums)
    if qual:QUALITATIVE_PANELS[panel]=tuple((PREFIX+k,TEST_LABELS[k]) for k in qual)
    if key in {"bacteriology","single_bacterial_culture"}:PANELS[panel]["delay_ms"]=259200000
    METHODS[panel]="fictional-csf-"+key.replace("_","-")+"/1"
    NOTES[panel]=("Fictional CSF compartment estimates. Interpret with the clinical presentation and paired serum where relevant. "
                  "A negative molecular or antibody result does not exclude disease.")
    if key=="intrathecal":
        NOTES[panel]+=" Bands and index are not specific to one disease. Serum and CSF are paired in this simulation."
    if key=="pressure":
        NOTES[panel]+=" Position and other measurement effects are not simulated."
UNITS={PREFIX+k:u for k,(_,u,_) in NUM.items()}
UNITS.update({PREFIX+k:None for k in CAT})
UNITS[PREFIX+"exam_pattern"]=None
UNITS.update({PREFIX+"vital_"+k:u for k,u in (("temp","Cel"),("rr","1/min"),("spo2","%"),("hr","1/min"),("sbp","mmHg"),("dbp","mmHg"))})
CATEGORIES={PREFIX+k:v for k,v in CAT.items()}
CATEGORIES[PREFIX+"exam_pattern"]=frozenset(cases.SIGNS)
CODED_PANELS=frozenset(PANELS)
LABEL_TO_PANEL={v["label"]:k for k,v in PANELS.items() }

# Patterns group overlapping conditions. A pathogen result never alone proves
# a syndrome. The rubric requires an examination and compatible CSF findings.
PATHWAYS={
 "neutrophilic":(("meningeal findings",frozenset({"sign:meningism"})),("neutrophilic pleocytosis",frozenset({"neutrophilic"})),("low glucose ratio",frozenset({"low_glucose_ratio"}))),
 "mixed":(("meningeal findings",frozenset({"sign:meningism"})),("pleocytosis",frozenset({"pleocytosis"})),("low glucose ratio",frozenset({"low_glucose_ratio"}))),
 "lymphocytic":(("meningeal or encephalopathic findings",frozenset({"sign:meningism","sign:encephalopathy","sign:multifocal"})),("lymphocytic pleocytosis",frozenset({"lymphocytic"}))),
 "intrathecal":(("visual pathway findings",frozenset({"sign:demyelination"})),("intrathecal bands",frozenset({"qual:ocb:restricted","qual:ocb:mixed"}))),
 "matched":(("matched bands",frozenset({"qual:ocb:matched"})),),
 "autoimmune":(("encephalopathy",frozenset({"sign:encephalopathy"})),("neural antibody",frozenset({"qual:nmdar:positive","qual:lgi1:positive"}))),
 "nmosd":(("visual pathway findings",frozenset({"sign:demyelination"})),("serum AQP4 antibody",frozenset({"qual:serum_aqp4:positive"}))),
 "mogad":(("visual pathway findings",frozenset({"sign:demyelination"})),("serum MOG antibody",frozenset({"qual:serum_mog:positive"}))),
 "root":(("areflexic weakness",frozenset({"sign:areflexia"})),("high protein",frozenset({"high_protein"})),("low cell count",frozenset({"low_wbc"}))),
 "malignant":(("multifocal neurological findings",frozenset({"sign:multifocal"})),("malignant cells or clonal population",frozenset({"qual:cytology:malignant","qual:flow:clonal"}))),
 "blood":(("abrupt severe headache",frozenset({"sign:thunderclap"})),("persistent blood",frozenset({"blood_final"})),("pigment present",frozenset({"qual:xanthochromia:present"}))),
 "traumatic":(("falling blood count across tubes",frozenset({"sample_clearing"})),),
 "pressure":(("optic disc swelling",frozenset({"sign:papilloedema"})),("raised pressure",frozenset({"high_pressure"}))),
 "unresolved":(("nonspecific examination",frozenset("sign:"+k for k in cases.SIGNS)),),
}
MARKER_RUBRIC=MarkerRubric(RUBRIC,PATHWAYS,frozenset(),frozenset({"csf_cells","csf_chemistry"}))
SOURCES=[
 {"title":"ARUP autoimmune encephalitis testing","url":"https://arupconsult.com/content/autoimmune-encephalitis"},
 {"title":"ARUP multiple sclerosis CSF testing","url":"https://arupconsult.com/content/multiple-sclerosis"},
 {"title":"ARUP CSF kappa light chains and oligoclonal bands","url":"https://arupconsult.com/ati/csf-kappa-free-light-chains-reflex-oligoclonal-banding"},
 {"title":"Mayo CSF glucose","url":"https://www.mayocliniclabs.com/test-catalog/Overview/152"},
 {"title":"Mayo CSF lactate","url":"https://www.mayocliniclabs.com/test-catalog/overview/601821"}]

def diagnoses(model):
    ident=model["phenotype"]["id"]
    mapping={"meningococcus":"neutrophilic","listeria":"mixed","viral":"lymphocytic","hsv":"lymphocytic",
      "vzv":"lymphocytic","hsv2":"lymphocytic","fungal":"lymphocytic","neuroborreliosis":"lymphocytic",
      "syphilis":"lymphocytic","demyelinating":"intrathecal","gbs":"root","hemorrhage":"blood"}
    if ident in {"autoimmune","lgI1"}:
        signal="nmdar" if ident=="autoimmune" else "lgi1"
        return ["autoimmune" if model["phenotype"]["tests"][signal]=="positive" else "unresolved"]
    if ident in {"nmosd","mogad"} and model["phenotype"]["tests"]["serum_"+("aqp4" if ident=="nmosd" else "mog")]!="positive":
        return ["unresolved"]
    if ident=="malignant" and model["phenotype"]["cytology"]!="malignant" and model["phenotype"]["flow"]!="clonal":
        return ["unresolved"]
    return [mapping.get(ident,ident) if ident!="nonspecific" else "unresolved"]

def grade(play,submission,catalog):
    return MARKER_RUBRIC.grade(play,submission,catalog,set(diagnoses(play["_private_case"]["clinical_model"])),
      evidence.roles,["The fictional CSF findings and neurological examination support a pattern.",
        "These results do not independently establish a cause."],
      {"scope":"Educational compartment estimates. Negative tests do not exclude disease.",
       "limitations":"No imaging, treatment response, full microbiology or clinical validation."},SOURCES)

def _value(values,key):
    import patient_state as patient
    r=values.get("state."+PREFIX+key)
    if not isinstance(r,dict) or r.get("owner")!=patient.OWNER or r.get("status")!="known" or r.get("unit")!=patient.UNITS["state."+PREFIX+key]:
        raise ValueError("unavailable CSF observation")
    return r["value"]

def vitals(values):
    get=lambda key:_value(values,"vital_"+key)
    return {"temperature_c":get("temp"),"respiratory_rate":get("rr"),"spo2_percent":get("spo2"),
            "heart_rate":get("hr"),"blood_pressure":str(get("sbp"))+"/"+str(get("dbp"))}

def examine(values,exam_id):
    if exam_id not in EXAMS:raise ValueError("unavailable CSF examination")
    if exam_id=="general":return {"findings":["General examination is nonlocalising."]},[]
    return {"findings":[cases.SIGNS[_value(values,"exam_pattern")]]},[]

def knowledge_topic(answers,topic):
    return topic,answers.get(topic,answers["unknown"]),[]

def report(model,values,panel,annotate,*,measured_body=None):
    import clinical_laboratory as lab
    if panel not in PANELS:raise ValueError("unavailable CSF investigation")
    body=lab.measure(values,model["sex"],annotate=annotate,panel=panel,model_version=model["version"]) if measured_body is None else measured_body
    roles=evidence.roles([{"kind":"investigation","label":PANELS[panel]["label"],"source_ms":0,"body":body}])
    return body,[d for d,checks in PATHWAYS.items() if all(roles&required for _,required in checks)]
