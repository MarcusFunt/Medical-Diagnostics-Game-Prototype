"""Visible fictional cardiac reports and evidence-based feedback."""
from __future__ import annotations

import math
import clinical_laboratory as lab
import patient_state as patient

RUBRIC="adult-cardiac-rubric/1"
DIAGNOSES={"systolic_pump_impairment":"Systolic pump impairment (modeled contributor)",
           "filling_pressure_impairment":"Impaired ventricular filling (modeled contributor)"}
WRITTEN={"echo_measurements":{"label":"Written echocardiography measurements","delay_ms":1800000},
         "chest_xray":{"label":"Chest radiograph report","delay_ms":1800000}}
BNP_LABEL="BNP"
FILLING_CLUE="Written filling assessment suggests impaired relaxation or filling."
CRACKLES="Fine bibasal crackles."
OEDEMA="Bilateral ankle pitting oedema."
XRAY="Bilateral interstitial opacities compatible with pulmonary congestion."
ECHO=(("ventricular_edv","LV end-diastolic volume","mL"),("ventricular_esv","LV end-systolic volume","mL"),
      ("stroke_volume","Stroke volume","mL"),("ejection_fraction","LV ejection fraction","%"),
      ("cardiac_output","Calculated cardiac output","L/min"),("heart_rate","Heart rate","1/min"))


def _value(values,key):
    record=values["state."+key]
    if record.get("status")!="known" or record.get("owner")!=patient.OWNER or record.get("unit")!=patient.UNITS["state."+key]:
        raise ValueError("unavailable cardiac observation")
    return record["value"]


def diagnoses(model):
    return [k for k in ("systolic_pump_impairment","filling_pressure_impairment") if model[k]]


def vitals(values):
    return {"temperature_c":_value(values,"temperature"),"respiratory_rate":_value(values,"respiratory_rate"),
            "spo2_percent":_value(values,"oxygen_saturation"),"heart_rate":_value(values,"heart_rate"),
            "blood_pressure":f'{_value(values,"systolic_pressure")}/{_value(values,"diastolic_pressure")}'}


def examine(values,exam_id):
    v=vitals(values)
    if exam_id=="general":
        return {"findings":["Alert, breathing more rapidly." if v["respiratory_rate"]>22
                            else "Alert during this fictional examination."],"vitals":v},[]
    if exam_id=="respiratory":
        present=_value(values,"basal_crackles")=="present"
        return {"findings":[CRACKLES if present else "No basal crackles heard in this fictional examination."]},["heart_failure"] if present else []
    if exam_id=="cardiovascular":
        present=_value(values,"peripheral_oedema")=="present"
        return {"findings":[f'Pulse {v["heart_rate"]} /min.',f'Blood pressure {v["blood_pressure"]} mmHg.',
                            OEDEMA if present else "No evident ankle pitting oedema."]},["heart_failure"] if present else []
    raise ValueError("unavailable cardiac examination")


def report(model,values,panel,annotate,*,measured_body=None):
    if panel=="bnp":
        body=(lab.measure(values,model["sex"],annotate=annotate,panel=panel,model_version=model["version"])
              if measured_body is None else measured_body)
        roles=lab.evidence_roles(body,model["sex"],panel)
        return body,["heart_failure"] if "raised_bnp" in roles else []
    if panel=="echo_measurements":
        body={"measurements":[{"name":name,"value":_value(values,key),"unit":unit,
                              "reference":"Illustrative authored measurement"} for key,name,unit in ECHO],
              "findings":[FILLING_CLUE if _value(values,"filling_clue")=="present"
                          else "No clear filling abnormality described in the written report."],
              "notes":["Fictional written echo measurements, not an actual ultrasound or catheterization.",
                       "Ejection fraction and cardiac output are calculated from the displayed volumes and heart rate."]}
        roles=evidence_roles([{"kind":"investigation","label":WRITTEN[panel]["label"],"body":body}])
        return body,[name for name,role in (("systolic_pump_impairment","reduced_ef"),
                                          ("filling_pressure_impairment","filling_clue")) if role in roles]
    if panel=="chest_xray":
        present=_value(values,"radiographic_congestion")=="present"
        return {"findings":[XRAY if present else "No clear radiographic congestion described in this fictional report."],
                "notes":["Fictional written chest radiograph; no X-ray image is available."]},["heart_failure"] if present else []
    raise ValueError("unavailable cardiac investigation")


def _number(value):
    return type(value) in (int,float) and 0<=value<=1e6 and math.isfinite(value)


def _measurements(body,expected):
    entries=body.get("measurements")
    if not isinstance(entries,list) or len(entries)!=len(expected):
        return None
    values={}
    for entry in entries:
        if not isinstance(entry,dict):
            return None
        name=entry.get("name")
        if (type(name) is not str or name in values or name not in expected
                or entry.get("unit")!=expected[name] or not _number(entry.get("value"))):
            return None
        values[name]=entry["value"]
    return values


def evidence_roles(items):
    roles=set()
    for item in items:
        body=item.get("body")
        if not isinstance(body,dict):
            continue
        if item.get("kind")=="interview":
            text=body.get("answer")
            if isinstance(text,str) and any(x in text for x in ("I get breathless when I walk","getting out of breath much more easily","lying flat makes it worse")):
                roles.add("compatible_history")
        elif item.get("kind")=="examination":
            findings=body.get("findings")
            if isinstance(findings,list) and any(x in findings for x in (CRACKLES,OEDEMA)):
                roles.add("congestion_exam")
        elif item.get("kind")=="investigation":
            label=item.get("label")
            if label==BNP_LABEL:
                m=_measurements(body,{"BNP":"pg/mL"})
                if m is not None and m["BNP"]>100:
                    roles.add("raised_bnp")
            elif label==WRITTEN["chest_xray"]["label"]:
                findings=body.get("findings")
                if isinstance(findings,list) and XRAY in findings:
                    roles.add("congestion_xray")
            elif label==WRITTEN["echo_measurements"]["label"]:
                m=_measurements(body,{name:unit for _,name,unit in ECHO})
                if m is None:
                    continue
                edv,esv,sv,ef,co,pulse=(m[name] for _,name,_ in ECHO)
                if (not 0<=esv<edv or not 0<sv<=edv or pulse<=0
                        or abs(sv-(edv-esv))>.051 or abs(ef-100*sv/edv)>.051
                        or abs(co-pulse*sv/1000)>.0051):
                    continue
                if ef<50:
                    roles.add("reduced_ef")
                findings=body.get("findings")
                if isinstance(findings,list) and FILLING_CLUE in findings:
                    roles.add("filling_clue")
    return roles


def grade(play,submission,catalog):
    model=play["_private_case"]["clinical_model"]
    truth=set(diagnoses(model))
    selected={submission["leading_diagnosis"],*submission["concurrent_diagnoses"]}
    cited=set(submission["cited_evidence_ids"])
    evidence=play["clinical"]["evidence"]
    roles=evidence_roles([e for e in evidence if e["id"] in cited])
    congestion=("compatible examination or written radiographic congestion",{"congestion_exam","congestion_xray"})
    pathways={
        "heart_failure":[("compatible dyspnoea history",{"compatible_history"}),congestion,
                         ("BNP or an abnormal modeled echo finding",{"raised_bnp","reduced_ef","filling_clue"})],
        "systolic_pump_impairment":[("reduced ejection fraction calculated from consistent released volumes",{"reduced_ef"}),
                                   ("compatible symptoms or congestion",{"compatible_history","congestion_exam","congestion_xray"})],
        "filling_pressure_impairment":[("compatible written filling-assessment clue",{"filling_clue"}),congestion],
    }
    supported={d for d,checks in pathways.items() if all(roles&alternatives for _,alternatives in checks)}
    cited_findings,missing_findings=[],[]
    for d in sorted(selected):
        if d not in pathways:
            missing_findings.append(f"{catalog[d]}: no modeled evidence pathway in this case family.")
            continue
        for description,alternatives in pathways[d]:
            target=cited_findings if roles&alternatives else missing_findings
            target.append(f"{catalog[d]}: {description}.")
    ordered={o["test_id"] for o in play["clinical"]["orders"].values()}
    released={o["test_id"] for o in play["clinical"]["orders"].values() if o["status"]=="released"}
    required={"bnp","echo_measurements","chest_xray"}
    specific=selected-{"heart_failure"}
    status="correct" if specific==truth else "partial" if selected&truth or "heart_failure" in selected else "incorrect"
    if ("heart_failure" in selected and selected<=truth|{"heart_failure"} and selected<=supported
            and not truth<=supported):
        status="appropriate_uncertainty"
    explanation=[]
    if model["systolic_pump_impairment"]:
        explanation.append("The fictional systolic component reduces the modeled ejection fraction and stroke volume.")
    if model["filling_pressure_impairment"]:
        explanation.append("The separate filling component raises the modeled filling-pressure proxy; ejection fraction need not be reduced.")
    explanation.append("The reported stroke volume, ejection fraction and output share the same ventricular volumes and rate. BNP, congestion signs and oxygenation overlap between cases.")
    return {"rubric_version":RUBRIC,"submitted_at_ms":submission["submitted_at_ms"],
        "reference_diagnoses":[d for d in catalog if d in truth],"reference_explanation":explanation,
        "dimensions":{
            "diagnostic_accuracy":{"status":status,"missed":sorted(truth-specific),"outside_reference":sorted(specific-truth)},
            "differential_quality":{"status":"covers_reference" if truth<=(
                set(submission["differential"])|set(submission["concurrent_diagnoses"])) else "partial",
                "ranked":submission["differential"]},
            "test_selection":{"status":"core_released" if required<=released else "incomplete",
                "required":sorted(required),"ordered":sorted(ordered),"released":sorted(released),
                "missing_released":sorted(required-released)},
            "evidence_binding":{"status":"none_cited" if not cited else "supported" if selected<=supported
                else "partial" if selected&supported else "insufficient","cited_count":len(cited),
                "supported_diagnoses":sorted(supported),"missing_diagnoses":sorted(selected-supported),
                "cited_findings":cited_findings,"missing_findings":missing_findings,
                "interpretation":"These are fictional compatible marker pathways, not validated heart-failure criteria. BNP alone or preserved EF alone cannot establish cause."},
            "reasoning":{"status":"recorded_unassessed" if submission.get("reasoning") else "not_recorded"}},
        "key_evidence":[{"item_id":e["id"],"observation":e["label"],"cited":e["id"] in cited,"supports":e["supports"]} for e in evidence],
        "uncertainty":{"scope":"Fictional bounded teaching model; free-text reasoning is not automatically assessed.",
            "cause":"No real echocardiography image, measured filling pressures, ECG mechanism, coronary etiology or treatment response is represented.",
            "interpretation":"Systolic and filling impairments are latent contributors, not mutually exclusive diagnostic EF categories or proof of a real patient's cause."},
        "sources":[{"title":"Rapid BNP measurement in acute dyspnoea","url":"https://pubmed.ncbi.nlm.nih.gov/12124404/"},
                   {"title":"BNP and reduced or preserved ejection fraction","url":"https://pubmed.ncbi.nlm.nih.gov/12798574/"},
                   {"title":"Exercise haemodynamics and preserved ejection fraction","url":"https://pubmed.ncbi.nlm.nih.gov/20543134/"},
                   {"title":"Lung congestion during exercise in preserved EF heart failure","url":"https://pubmed.ncbi.nlm.nih.gov/31609443/"},
                   {"title":"BNP and renal function in acute dyspnoea","url":"https://pubmed.ncbi.nlm.nih.gov/12612980/"},
                   {"title":"Body mass and BNP measurement","url":"https://pubmed.ncbi.nlm.nih.gov/16644321/"}]}
