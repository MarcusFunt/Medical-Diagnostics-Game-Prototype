"""Bounded fictional immune endotypes and organ effects, independent of assay order.

These are teaching distributions, not estimates of clinical sensitivity or
specificity. Antibody detection and tissue injury are deliberately separable.
"""
import hashlib
from types import MappingProxyType
import autoimmune_catalog as catalog
import whole_body_cases as whole

# Observed examination findings, shared by different immune endotypes.
SIGNS = {
 "joints":"Several small hand joints are visibly swollen and tender on examination.",
 "sicca":"The oral mucosa appears dry and the tear film is reduced on bedside examination.",
 "lupus":"There is a sun-exposed facial rash and tenderness of several small joints.",
 "sclerosis":"The fingers have thickened skin and visible colour changes at the fingertips.",
 "muscle":"Hip flexion and shoulder abduction are weak against resistance.",
 "muscle_rash":"Proximal muscle power is reduced and the eyelid skin has a violaceous rash.",
 "renal":"Urine dipstick shows blood and protein on bedside examination.",
 "lung_renal":"There are inspiratory crackles and urine dipstick shows blood.",
 "thrombosis":"One calf is swollen and tender compared with the other.",
 "thyroid_low":"The skin is cool and dry and the resting pulse is slow.",
 "thyroid_high":"A fine hand tremor and a rapid resting pulse are observed.",
 "islet":"The mouth is dry and there is reduced skin turgor.",
 "adrenal":"There is darkening of the palmar creases and a postural fall in blood pressure.",
 "gut":"There is mild abdominal distension and conjunctival pallor.",
 "gastric":"The tongue is smooth and pale; vibration sense at the toes is reduced.",
 "liver":"The sclerae are yellow and the liver edge is mildly tender.",
 "cholestatic":"There are scratch marks and mild scleral yellowing.",
 "nephrotic":"There is pitting oedema at both ankles.",
 "junction":"Eyelid droop increases with sustained upward gaze and improves after rest.",
 "encephalitis":"The patient is disoriented and has difficulty retaining new information.",
 "demyelination":"Visual acuity is reduced in one eye and colour perception is impaired.",
 "skin_blister":"There are tense blisters on an erythematous base.",
 "skin_erosion":"There are shallow oral erosions and fragile skin blisters.",
 "neuropathy":"Distal sensation is reduced and tendon reflexes are diminished.",
 "none":"No definite abnormality is found on the focused examination.",
}
# id, description, examination pattern, principal assay, optional associated assays.
# Descriptions identify a compatible pattern, not a confirmed disease.
ROWS = (
 ("lupus","Lupus-associated pattern","lupus","dsdna",("ana","sm")),
 ("lupus_sm","Smith-associated lupus pattern","lupus","sm",("ana","dsdna")),
 ("sjogren","Sjögren-associated pattern","sicca","ro60",("ana","ro52","la")),
 ("mixed_ctd","Mixed connective tissue pattern","joints","u1rnp",("ana",)),
 ("ra","Seropositive inflammatory arthritis pattern","joints","ccp",("rf",)),
 ("rf_arthritis","Rheumatoid-factor-associated arthritis pattern","joints","rf",()),
 ("ssc_centromere","Centromere-associated sclerosis pattern","sclerosis","centromere",("ana",)),
 ("ssc_scl70","Topoisomerase-associated sclerosis pattern","sclerosis","scl70",("ana",)),
 ("ssc_rna","RNA-polymerase-associated sclerosis pattern","sclerosis","rnapiii",("ana",)),
 ("overlap","Overlap connective tissue pattern","muscle","pm_scl",("ana","u1rnp")),
 ("antisynthetase","Antisynthetase-associated pattern","muscle","jo1",()),
 ("pl7","PL-7-associated muscle pattern","muscle", "pl7",()),
 ("pl12","PL-12-associated muscle pattern","muscle","pl12",()),
 ("ej","EJ-associated muscle pattern","muscle","ej",()),
 ("oj","OJ-associated muscle pattern","muscle","oj",()),
 ("mi2","Mi-2-associated dermatomyositis pattern","muscle_rash","mi2",()),
 ("mda5","MDA5-associated skin and muscle pattern","muscle_rash","mda5",()),
 ("tif1g","TIF1-gamma-associated myositis pattern","muscle_rash","tif1g",()),
 ("nxp2","NXP2-associated myositis pattern","muscle_rash","nxp2",()),
 ("sae","SAE-associated myositis pattern","muscle_rash","sae",()),
 ("srp","SRP-associated myopathy pattern","muscle","srp",()),
 ("hmgcr","HMGCR-associated myopathy pattern","muscle","hmgcr",()),
 ("pr3","PR3-associated vasculitis pattern","lung_renal","pr3",()),
 ("mpo","MPO-associated vasculitis pattern","renal","mpo",()),
 ("gbm","GBM-associated renal pattern","lung_renal","gbm",()),
 ("aps","Antiphospholipid-associated thrombosis pattern","thrombosis","acl_g",("b2gp_g","lupus_anticoagulant")),
 ("aps_igm","IgM antiphospholipid-associated pattern","thrombosis","b2gp_m",("acl_m",)),
 ("thyroid_low","Autoimmune thyroid-deficit pattern","thyroid_low","tpo",("tg",)),
 ("thyroid_high","TSH-receptor-associated thyroid pattern","thyroid_high","trab",()),
 ("islet","Islet-autoantibody-associated glucose pattern","islet","gad65",("ia2","znt8")),
 ("islet_ia2","IA-2-associated glucose pattern","islet","ia2",()),
 ("islet_znt8","ZnT8-associated glucose pattern","islet","znt8",()),
 ("islet_insulin","Insulin-autoantibody-associated glucose pattern","islet","insulin_ab",()),
 ("adrenal","Adrenal-autoantibody-associated pattern","adrenal","cyp21",()),
 ("coeliac","Coeliac-associated serology pattern","gut","ttg_a",("ema_a",)),
 ("coeliac_iga_low","IgG coeliac-serology pattern","gut","ttg_g",("dgp_g",)),
 ("coeliac_dgp","DGP-associated gut pattern","gut","dgp_a",()),
 ("gastric","Intrinsic-factor-associated deficiency pattern","gastric","intrinsic",("parietal",)),
 ("gastric_parietal","Parietal-cell-associated gastric pattern","gastric","parietal",()),
 ("aih","Autoimmune-hepatitis-associated pattern","liver","sma",("actin","ana")),
 ("aih_lkm","LKM-associated hepatitis pattern","liver","lkm1",("lc1",)),
 ("aih_sla","SLA-associated hepatitis pattern","liver","sla",()),
 ("pbc","Mitochondrial-antibody-associated cholestatic pattern","cholestatic","ama_m2",("ama",)),
 ("pbc_gp210","gp210-associated cholestatic pattern","cholestatic","gp210",()),
 ("pbc_sp100","sp100-associated cholestatic pattern","cholestatic","sp100",()),
 ("membranous","PLA2R-associated nephrotic pattern","nephrotic","pla2r",()),
 ("membranous_thsd","THSD7A-associated nephrotic pattern","nephrotic","thsd7a",()),
 ("mg","AChR-associated fatigable weakness pattern","junction","achr",()),
 ("mg_musk","MuSK-associated fatigable weakness pattern","junction","musk",()),
 ("mg_lrp","LRP4-associated weakness pattern","junction","lrp4",()),
 ("nmdar","NMDA-receptor-associated encephalopathy pattern","encephalitis","csf_nmdar",()),
 ("lgi1","LGI1-associated encephalopathy pattern","encephalitis","lgi1",()),
 ("caspr2","CASPR2-associated neurological pattern","neuropathy","caspr2",()),
 ("gabab","GABA-B-associated encephalopathy pattern","encephalitis","csf_gabab",()),
 ("ampa","AMPA-associated encephalopathy pattern","encephalitis","csf_ampa",()),
 ("aqp4","AQP4-associated visual pathway pattern","demyelination","aqp4",()),
 ("mog","MOG-associated visual pathway pattern","demyelination","mog",()),
 ("gad_neuro","GAD-associated neurological pattern","neuropathy","csf_gad65",()),
 ("hu","Hu-associated neurological pattern","neuropathy","hu",()),
 ("yo","Yo-associated neurological pattern","neuropathy","yo",()),
 ("ri","Ri-associated neurological pattern","neuropathy","ri",()),
 ("pemphigoid","Pemphigoid-associated blistering pattern","skin_blister","bp180",("bp230",)),
 ("pemphigus","Pemphigus-associated blistering pattern","skin_erosion","dsg3",("dsg1",)),
)
MECHANISMS = {
 "joints":{"chronic_inflammation":.75}, "sicca":{"chronic_inflammation":.55},
 "lupus":{"chronic_inflammation":.8,"chronic_nephropathy":.35},
 "sclerosis":{"chronic_inflammation":.55}, "muscle":{"chronic_inflammation":.6},
 "muscle_rash":{"chronic_inflammation":.7}, "renal":{"acute_tubular_injury":.7,"chronic_inflammation":.55},
 "lung_renal":{"acute_tubular_injury":.75,"chronic_inflammation":.5},
 "thrombosis":{"chronic_inflammation":.25}, "thyroid_low":{"hypothyroidism":.85},
 "thyroid_high":{"thyrotoxicosis":.8}, "islet":{"insulin_deficiency":.85,"volume_depletion":.45},
 "adrenal":{"primary_adrenal_insufficiency":.8}, "gut":{"iron_deficiency":.7,"chronic_inflammation":.35},
 "gastric":{"cobalamin_deficiency":.85}, "liver":{"hepatocellular_injury":.8},
 "cholestatic":{"cholestasis":.85}, "nephrotic":{"chronic_nephropathy":.4,"volume_depletion":.15},
 "junction":{}, "encephalitis":{"chronic_inflammation":.25},
 "demyelination":{"chronic_inflammation":.2}, "neuropathy":{"chronic_inflammation":.2},
 "skin_blister":{"chronic_inflammation":.5}, "skin_erosion":{"chronic_inflammation":.5},
}
# Different antibody profiles can describe the same clinical pattern.
CANONICAL = {
 **dict.fromkeys(("lupus_sm",),"lupus"),
 **dict.fromkeys(("rf_arthritis",),"ra"),
 **dict.fromkeys(("ssc_scl70","ssc_rna"),"ssc_centromere"),
 **dict.fromkeys(("pl7","pl12","ej","oj"),"antisynthetase"),
 **dict.fromkeys(("mda5","tif1g","nxp2","sae"),"mi2"),
 **dict.fromkeys(("hmgcr",),"srp"), "aps_igm":"aps",
 **dict.fromkeys(("islet_ia2","islet_znt8","islet_insulin"),"islet"),
 **dict.fromkeys(("coeliac_iga_low","coeliac_dgp"),"coeliac"),
 "gastric_parietal":"gastric",
 **dict.fromkeys(("aih_lkm","aih_sla"),"aih"),
 **dict.fromkeys(("pbc_gp210","pbc_sp100"),"pbc"),
 "membranous_thsd":"membranous",
 **dict.fromkeys(("mg_musk","mg_lrp"),"mg"),
}
def diagnosis_id(ident):return CANONICAL.get(ident,ident)
UNRESOLVED = "immune_unresolved"
CONTROLS = (("seronegative_joint","joints"),("seronegative_sicca","sicca"),
            ("seronegative_junction","junction"),("incidental","none"))
BY_ID = MappingProxyType({row[0]:row for row in ROWS})
assert len(BY_ID)==len(ROWS) and all(organ in SIGNS and ab in catalog.ALL_KEYS
    and set(extra)<=catalog.ALL_KEYS for _,_,organ,ab,extra in ROWS)

def draw(seed, key):
    return int.from_bytes(hashlib.sha256(f"immune/1:{seed}:{key}".encode()).digest()[:8],"big")/2**64

def result_map(seed, row, negative=False, incidental=False):
    results={k:"negative" for k in catalog.ALL_KEYS}
    if row and not negative:
        _,_,organ,anchor,extra=row
        results[anchor]="positive"
        for k in extra:
            results[k]="positive" if draw(seed,"associated:"+k)<.78 else "negative"
        if organ in {"lupus","sicca","sclerosis"} or anchor in {"u1rnp","pm_scl"}:
            results["ana"]="positive"
        if anchor.startswith("csf_") and anchor[4:] in catalog.TARGETS:
            if anchor=="csf_nmdar":
                share=draw(seed,"serum:nmdar")
                results["nmdar"]="positive" if share<.55 else "equivocal" if share<.8 else "negative"
            else:results[anchor[4:]]="positive"
        elif anchor in catalog.CSF and anchor not in {"gad65","aqp4","mog"}:
            results["csf_"+anchor]="positive" if draw(seed,"csf:"+anchor)<.72 else "negative"
        # Serum GAD can reflect islet autoimmunity without neurological disease.
        if anchor=="gad65" and organ=="islet": results["csf_gad65"]="negative"
    if incidental:
        results["ana"]="positive"
    return results

def make(seed):
    if type(seed) is not int or not 0<=seed<=2**31-1: raise ValueError("invalid immune seed")
    index=seed%(len(ROWS)+len(CONTROLS))
    cycle=seed//(len(ROWS)+len(CONTROLS))
    row=ROWS[index] if index<len(ROWS) else None
    if row:
        ident,_,organ,anchor,_=row
        # A subset of otherwise compatible clinical presentations is seronegative.
        negative=cycle%8==7
    else:
        ident,organ=CONTROLS[index-len(ROWS)]
        anchor=None
        negative=True
    results=result_map(seed,row,negative,ident=="incidental")
    iga=round(.025+draw(seed,"iga")*.055,3) if ident=="coeliac_iga_low" else round(1.0+2.7*draw(seed,"iga"),3)
    if ident=="coeliac_iga_low" and not negative:
        results["ttg_a"]="negative"; results["ema_a"]="negative"
    titre=(80,160,320,640)[min(3,int(draw(seed,"titre")*4))] if results["ana"]=="positive" else 0
    return {"id":ident,"organ":organ,"anchor":anchor if row and not negative else None,
            "results":results,"ana_titre":titre,"total_iga":iga,"negative":negative}

def physiology(seed, immune, time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1: raise ValueError("invalid immune time")
    base=whole.profile(seed,whole.VERSION_V11)
    record=base["patient_spec"]
    severity=.55+.35*draw(seed,"severity")
    mechanisms={k:round(v*severity,6) for k,v in MECHANISMS[immune["organ"]].items()} if immune["organ"]!="none" else {}
    durations={k:8760.0 for k in mechanisms}
    record["disease"]={"mechanisms":mechanisms,"elapsed_hours":8760.0,"durations":durations}
    record["exposures"]={}
    return whole.evaluate(base,time_ms)
