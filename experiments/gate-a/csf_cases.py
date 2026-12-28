"""Fictional CSF syndromes and independently timed compartment drivers."""
import hashlib
from types import MappingProxyType
import csf_physiology as csf
import whole_body_cases as whole

SIGNS={
 "meningism":"Neck flexion is uncomfortable and light aggravates the headache.",
 "encephalopathy":"The patient is disoriented and has difficulty retaining new information.",
 "demyelination":"Visual acuity and colour perception are reduced in one eye.",
 "areflexia":"Ankle reflexes are absent and both legs are weak.",
 "thunderclap":"The patient describes an abrupt severe headache and is uncomfortable with neck movement.",
 "papilloedema":"The optic disc margins are swollen on examination.",
 "multifocal":"There are asymmetric cranial nerve findings and reduced leg strength.",
 "normal":"No definite abnormality is found on the focused neurological examination.",
}
# id, pattern label, examination, drivers, optional assay signal, systemic body mechanisms
ROWS=(
 ("neutrophilic","Neutrophilic meningeal inflammation pattern","meningism",
  {"neutrophilic":.75,"barrier":.75,"glucose_use":.85,"lactate":.85,"pressure":.7},"pneumococcus",{"systemic_infection":.7}),
 ("meningococcus","Acute neutrophilic meningeal pattern","meningism",
  {"neutrophilic":.9,"barrier":.65,"glucose_use":.8,"lactate":.9,"pressure":.6},"meningococcus",{"systemic_infection":.8}),
 ("listeria","Mixed inflammatory meningeal pattern","meningism",
  {"neutrophilic":.35,"lymphocytic":.55,"barrier":.7,"glucose_use":.65,"lactate":.75},"listeria",{"systemic_infection":.65}),
 ("viral","Lymphocytic meningeal inflammation pattern","meningism",
  {"lymphocytic":.75,"barrier":.35,"pressure":.25},"enterovirus",{"chronic_inflammation":.3}),
 ("hsv","Encephalitic inflammatory pattern","encephalopathy",
  {"lymphocytic":.85,"barrier":.5,"lactate":.25,"pressure":.3},"hsv1",{"chronic_inflammation":.4}),
 ("vzv","Viral-associated CNS inflammation pattern","encephalopathy",
  {"lymphocytic":.7,"barrier":.45,"intrathecal":.25},"vzv",{"chronic_inflammation":.35}),
 ("hsv2","Lymphocytic CNS inflammation pattern","meningism",
  {"lymphocytic":.65,"barrier":.35},"hsv2",{"chronic_inflammation":.25}),
 ("fungal","Low-glucose lymphocytic inflammation pattern","meningism",
  {"lymphocytic":.55,"barrier":.8,"glucose_use":.8,"pressure":.85,"lactate":.55},"cryptococcal_antigen",{"chronic_inflammation":.45}),
 ("neuroborreliosis","Intrathecal infection-associated pattern","meningism",
  {"lymphocytic":.55,"barrier":.55,"intrathecal":.45},"lyme_index",{"chronic_inflammation":.45}),
 ("syphilis","Intrathecal infection-associated neurological pattern","multifocal",
  {"lymphocytic":.45,"barrier":.6,"intrathecal":.4},"vdrl",{"chronic_inflammation":.35}),
 ("demyelinating","Intrathecal inflammatory demyelination pattern","demyelination",
  {"lymphocytic":.12,"barrier":.12,"intrathecal":.85},None,{"chronic_inflammation":.2}),
 ("matched","Systemic inflammatory bands pattern","normal",
  {"systemic_igg":.85,"barrier":.2},None,{"chronic_inflammation":.55}),
 ("autoimmune","Autoimmune encephalitis-associated pattern","encephalopathy",
  {"lymphocytic":.3,"intrathecal":.65,"barrier":.2},"nmdar",{"chronic_inflammation":.2}),
 ("lgI1","Neural-antibody-associated encephalitic pattern","encephalopathy",
  {"lymphocytic":.08,"intrathecal":.18,"barrier":.12},"lgi1",{"chronic_inflammation":.15}),
 ("nmosd","AQP4-associated visual pathway pattern","demyelination",
  {"lymphocytic":.16,"barrier":.2},"serum_aqp4",{"chronic_inflammation":.2}),
 ("mogad","MOG-associated visual pathway pattern","demyelination",
  {"lymphocytic":.2,"barrier":.25},"serum_mog",{"chronic_inflammation":.2}),
 ("gbs","Nerve-root barrier dysfunction pattern","areflexia",
  {"root_injury":.85,"barrier":.25},None,{}),
 ("malignant","Malignant CSF involvement pattern","multifocal",
  {"malignant":.9,"barrier":.65,"glucose_use":.5,"pressure":.55},None,{}),
 ("hemorrhage","Intrathecal blood pattern","thunderclap",
  {"blood":.85,"pressure":.5,"barrier":.3},None,{}),
 ("traumatic","Blood-contaminated sample pattern","normal",
  {"contamination":.85},None,{}),
 ("pressure","Raised CSF pressure pattern","papilloedema",
  {"pressure":.9},None,{}),
 ("nonspecific","Nonspecific CSF findings","normal",{},None,{}),
)
BY_ID=MappingProxyType({r[0]:r for r in ROWS})
assert len(BY_ID)==len(ROWS)

def draw(seed,key):
    return int.from_bytes(hashlib.sha256(f"csf/1:{seed}:{key}".encode()).digest()[:8],"big")/2**64

def profile_data(seed):
    if type(seed) is not int or not 0<=seed<=2**31-1:raise ValueError("invalid CSF seed")
    row=ROWS[seed%len(ROWS)]
    ident,_,sign,drivers,signal,_=row
    variant=(seed//len(ROWS))%6
    scale=.78+.22*draw(seed,"severity")
    mechanisms={k:round(v*scale,6) for k,v in drivers.items()}
    ages={k:round(18+100*draw(seed,"age:"+k),3) for k in mechanisms}
    for key in ("intrathecal","systemic_igg"):
        if key in ages and mechanisms[key]>=.5:
            ages[key]=round(180+100*draw(seed,"age:"+key),3)
    if "blood" in ages:ages["blood"]=round(18+30*draw(seed,"blood_age"),3)
    detected=signal if signal and (variant!=5 or signal=="lgi1") else None
    tests={k:"negative" for k in (*csf.PATHOGENS,*csf.EXTRA,*csf.NEURAL,*csf.SERUM_NEURAL)}
    if detected:tests[detected]="positive"
    if detected in {"pneumococcus","meningococcus","listeria","haemophilus","group_b_strep","e_coli_k1"}:
        tests["gram_stain"]="positive"
        tests["bacterial_culture"]="positive" if variant in (0,1,2,3) else "negative"
    if ident=="malignant":
        cytology="malignant" if variant!=5 else "atypical"
        flow="clonal" if variant not in (4,5) else "indeterminate"
    else:cytology="negative";flow="negative"
    return {"id":ident,"sign":sign,"drivers":mechanisms,"ages":ages,"tests":tests,
            "cytology":cytology,"flow":flow,"variant":variant}

def serum_state(seed,record,time_ms):
    base=whole.profile(seed,whole.VERSION_V11)
    row=BY_ID[record["id"]]
    spec=base["patient_spec"]
    mechanisms=dict(row[5])
    spec["disease"]={"mechanisms":mechanisms,"elapsed_hours":240,
                      "durations":{k:240 for k in mechanisms}}
    spec["exposures"]={}
    raw=whole.evaluate(base,time_ms)
    return {"glucose":raw["glucose"],"albumin":raw["albumin"],
            "igg":9+3*draw(seed,"serum_igg")+2*record["drivers"].get("systemic_igg",0),
            "vital_temp":raw["temperature"],"vital_rr":raw["respiratory_rate"],
            "vital_spo2":raw["pulse_oximetry"],"vital_hr":raw["heart_rate"],
            "vital_sbp":raw["systolic_pressure"],"vital_dbp":raw["diastolic_pressure"]}

def state(seed,record,time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1:raise ValueError("invalid CSF time")
    hours=time_ms/3600000
    durations={k:min(87600,v+hours) for k,v in record["ages"].items()}
    serum=serum_state(seed,record,time_ms)
    values=csf.evaluate(record["drivers"],durations,serum,draw(seed,"baseline"))
    return {**values,**{k:v for k,v in serum.items() if k.startswith("vital_")},**record["tests"],"cytology":record["cytology"],"flow":record["flow"],
            "exam_pattern":record["sign"]}
