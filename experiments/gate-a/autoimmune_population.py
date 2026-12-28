"""Reproducible fictional autoimmune cases with shared whole-body projections."""
import autoimmune_pathology as immune

VERSION="adult-autoimmune-serology-v1"
HORIZON_MS=21600000
AGE_RANGE=(18,90)
CONTEXT={
 "ctx_haemoglobin":("haemoglobin","g/L"),"ctx_platelets":("platelets","10^9/L"),
 "ctx_crp":("c_reactive_protein","mg/L"),"ctx_creatinine":("creatinine","umol/L"),
 "ctx_albumin":("albumin","g/L"),"ctx_alt":("alanine_aminotransferase","U/L"),
 "ctx_alp":("alkaline_phosphatase","U/L"),"ctx_glucose":("glucose","mmol/L"),
 "ctx_tsh":("thyrotropin","mIU/L"),"ctx_ft4":("free_thyroxine","pmol/L"),
 "ctx_acr":("urine_albumin_creatinine","mg/mmol"),
 "ctx_temperature":("temperature","Cel"),"ctx_rr":("respiratory_rate","1/min"),
 "ctx_spo2":("pulse_oximetry","%"),"ctx_hr":("heart_rate","1/min"),
 "ctx_sbp":("systolic_pressure","mmHg"),"ctx_dbp":("diastolic_pressure","mmHg"),
}

def profile(seed):
    p=immune.make(seed)
    import whole_body_cases as whole
    base=whole.profile(seed,whole.VERSION_V11)
    severity=round(.55+.35*immune.draw(seed,"severity"),6)
    return {"age":base["age"],"sex":base["sex"],"variation":base["variation"],
            "pathologies":{immune.diagnosis_id(p["id"]):severity},"phenotype":p}

def trajectory(model,time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1:raise ValueError("invalid immune time")
    p=model["phenotype"]
    raw=immune.physiology(model["seed"],p,time_ms)
    v={"ai_"+k:round(raw[name],4) for k,(name,_) in CONTEXT.items()}
    v.update({"ai_"+k:value for k,value in p["results"].items()})
    v.update(ai_ana_titre=p["ana_titre"],ai_total_iga=p["total_iga"],ai_exam_pattern=p["organ"])
    muscle=p["organ"] in {"muscle","muscle_rash"}
    v["ai_ctx_ck"]=round(65+75*immune.draw(model["seed"],"ck")+
                           (850*(.55+.35*immune.draw(model["seed"],"severity")) if muscle else 0),2)
    return v

def symptom_report(model):
    organ=model["phenotype"]["organ"]
    descriptions={
      "joints":"My hands have been stiff and sore, especially in the morning.",
      "sicca":"My eyes and mouth have been unusually dry.",
      "lupus":"I have noticed a rash after being in the sun and sore joints.",
      "sclerosis":"My fingers sometimes change colour in the cold.",
      "muscle":"It has become harder to climb stairs or lift things overhead.",
      "muscle_rash":"My shoulders feel weak and I have noticed a rash around my eyes.",
      "renal":"My urine has looked darker and I have been passing less.",
      "lung_renal":"My urine has looked darker and I have felt short of breath.",
      "thrombosis":"One calf has become sore and swollen.",
      "thyroid_low":"I have been feeling colder than usual.",
      "thyroid_high":"I have been feeling hot and aware of my heartbeat.",
      "islet":"I have been very thirsty and passing more urine.",
      "adrenal":"I feel dizzy on standing and have been craving salt.",
      "gut":"My bowels have been more troublesome and I have lost weight.",
      "gastric":"I have been tired and have noticed tingling in my feet.",
      "liver":"I have been tired and noticed yellowing of my eyes.",
      "cholestatic":"I have been itchy and noticed my eyes look yellow.",
      "nephrotic":"My ankles have been swelling and my urine looks frothy.",
      "junction":"My eyelid droops more when I am tired and improves after rest.",
      "encephalitis":"I have been having trouble remembering recent things.",
      "demyelination":"My vision in one eye has become blurred.",
      "neuropathy":"My feet have felt numb and my balance has changed.",
      "skin_blister":"I have developed itchy blisters on my skin.",
      "skin_erosion":"My mouth is sore and I have developed fragile blisters.",
      "none":"I have not noticed a clear new symptom.",
    }
    text=descriptions[organ]
    return {"presenting":text,"fatigue":"I have felt less energetic recently." if organ!="none" else "My energy seems usual.",
            "onset":"It has been noticeable for several weeks." if organ!="none" else "There has been no clear onset.",
            "autoimmune_features":text,"unknown":"I am not sure what you mean."}
