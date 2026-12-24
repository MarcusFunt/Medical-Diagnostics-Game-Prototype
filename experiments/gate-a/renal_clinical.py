"""Visible renal case reports and evidence rubric for a fictional teaching model."""
from __future__ import annotations

import math
import clinical_laboratory as lab
import patient_state as patient

RUBRIC="adult-renal-rubric/1"
DIAGNOSES={
    "acute_tubular_injury":"Acute tubular injury (modeled pattern)",
    "renal_dysfunction_unspecified":"Renal dysfunction, cause unspecified",
}
WRITTEN={
    "prior_creatinine":{"label":"Prior creatinine record","delay_ms":900000},
    "urine_sediment":{"label":"Urine sediment report","delay_ms":1800000},
}
PRIOR_NAME="Prior serum creatinine"
CR_UNIT=next(unit for key,name,unit,reference in lab.CHEMISTRY if key=="creatinine")
SEDIMENT_NAMES=("Granular casts","Renal tubular epithelial cells")
SEDIMENT_DISPLAY={"not_seen":"Not seen","few":"Few","several":"Several"}
SEDIMENT_REFERENCE="Not seen (illustrative)"
DRY="Mucous membranes appear dry."
LOW_INTAKE="I've had trouble keeping up with fluids since I felt unwell."
GI="I recently had an upset stomach and haven't eaten as usual."


def _value(values,key):
    record=values["state."+key]
    if (record.get("status")!="known" or record.get("owner")!=patient.OWNER
            or record.get("unit")!=patient.UNITS["state."+key]):
        raise ValueError("unavailable renal observation")
    return record["value"]


def diagnoses(model):
    return [key for key,flag in (("volume_depletion",model["volume_depletion"]),
                                ("acute_tubular_injury",model["acute_tubular_injury"])) if flag]


def vitals(values):
    return {"temperature_c":_value(values,"temperature"),
            "respiratory_rate":_value(values,"respiratory_rate"),
            "spo2_percent":_value(values,"oxygen_saturation"),"heart_rate":_value(values,"heart_rate"),
            "blood_pressure":f'{_value(values,"systolic_pressure")}/{_value(values,"diastolic_pressure")}'}


def examine(values,exam_id):
    v=vitals(values)
    if exam_id=="general":
        dry=_value(values,"dry_mucosa")=="present"
        findings=[DRY if dry else "Mucous membranes do not appear dry.",
                  "Alert during this fictional examination."]
        return {"findings":findings,"vitals":v},["volume_depletion"] if dry else []
    if exam_id=="cardiovascular":
        return {"findings":[f'Pulse {v["heart_rate"]} /min.',f'Blood pressure {v["blood_pressure"]} mmHg.',
                            "Detailed cardiac signs are not modeled in this assessment."]},[]
    raise ValueError("unavailable renal examination")


def report(model,values,panel,annotate,*,measured_body=None):
    if panel in ("cbc","chemistry"):
        body=measured_body if measured_body is not None else lab.measure(values,model["sex"],annotate=annotate,panel=panel,model_version=model["version"])
        roles=lab.evidence_roles(body,model["sex"],panel)
        return body,["renal_dysfunction_unspecified"] if "raised_creatinine" in roles else []
    if panel=="prior_creatinine":
        if "state.prior_creatinine" not in values:
            if "state.prior_creatinine_age_days" in values:
                raise ValueError("invalid historical record")
            return {"collection_context":{"kind":"historical_chart","days_before_encounter":None},
                    "findings":["No prior creatinine result is available."],
                    "notes":["Chart retrieval, not a new blood sample. Missing history is not a normal result."]},[]
        days=_value(values,"prior_creatinine_age_days")
        return {"collection_context":{"kind":"historical_chart","days_before_encounter":days},
                "measurements":[{"name":PRIOR_NAME,"value":_value(values,"prior_creatinine"),
                                 "unit":CR_UNIT,"reference":"Historical result"}],
                "notes":[f"Fictional prior chart result collected {days} days before this encounter.",
                         "The encounter source time records chart retrieval, not when this sample was collected."]},[]
    if panel=="urine_sediment":
        raw=[_value(values,k) for k in ("granular_casts","tubular_cells")]
        if any(s not in SEDIMENT_DISPLAY for s in raw):
            raise ValueError("invalid sediment category")
        items=[{"name":name,"value":SEDIMENT_DISPLAY[val],"reference":SEDIMENT_REFERENCE}
               for name,val in zip(SEDIMENT_NAMES,raw)]
        supports=["acute_tubular_injury"] if "several" in raw or raw==["few","few"] else []
        return {"qualitative":items,"notes":["Fictional written sediment assessment; no microscopy image is available.",
                         "Sediment findings may be compatible with tubular injury but do not establish its cause."]},supports
    raise ValueError("unavailable renal investigation")


def _number(value):
    return type(value) in (int,float) and 0<=value<=1e6 and math.isfinite(value)


def _measurements(body,expected):
    entries=body.get("measurements")
    if not isinstance(entries,list) or len(entries)!=len(expected):
        return None
    result={}
    for entry in entries:
        if not isinstance(entry,dict):
            return None
        name=entry.get("name")
        if (type(name) is not str or name in result or name not in expected
                or entry.get("unit")!=expected[name] or not _number(entry.get("value"))):
            return None
        result[name]=entry["value"]
    return result


def evidence_roles(items,sex,*,current_label="Chemistry panel",current_specs=None):
    """Only cited, released, visible findings can support a renal pathway.

    These marker relationships are illustrative educational signals, not
    clinical AKI staging or definitive cause criteria.
    """
    if current_specs is None:
        current_specs=lab.CHEMISTRY
    roles=set()
    creatinine=[]
    prior=set()
    for item in items:
        body=item.get("body")
        if not isinstance(body,dict):
            continue
        if item.get("kind")=="interview":
            text=body.get("answer")
            if isinstance(text,str) and any(x in text for x in (LOW_INTAKE,GI)):
                roles.add("volume_history")
        elif item.get("kind")=="examination":
            findings=body.get("findings")
            if isinstance(findings,list) and DRY in findings:
                roles.add("dry_mucosa")
        elif item.get("kind")=="investigation":
            label=item.get("label")
            if label==current_label:
                m=_measurements(body,{name:unit for _,name,unit,_ in current_specs})
                source=item.get("source_ms")
                if m is None or type(source) is not int or source<0:
                    continue
                creatinine.append((source,m["Creatinine"]))
                if m["Creatinine"]>(90 if sex=="female" else 110):
                    roles.add("raised_creatinine")
            elif label==WRITTEN["prior_creatinine"]["label"]:
                context=body.get("collection_context")
                m=_measurements(body,{PRIOR_NAME:CR_UNIT})
                days=context.get("days_before_encounter") if isinstance(context,dict) else None
                if (m is not None and isinstance(context,dict) and context.get("kind")=="historical_chart"
                        and type(days) is int and 14<=days<=180):
                    prior.add(m[PRIOR_NAME])
            elif label==WRITTEN["urine_sediment"]["label"]:
                entries=body.get("qualitative")
                if not isinstance(entries,list) or len(entries)!=len(SEDIMENT_NAMES):
                    continue
                results={}
                for entry in entries:
                    if (not isinstance(entry,dict) or type(entry.get("name")) is not str
                            or entry["name"] not in SEDIMENT_NAMES or entry["name"] in results
                            or entry.get("value") not in SEDIMENT_DISPLAY.values()):
                        break
                    results[entry["name"]]=entry["value"]
                if len(results)==2 and ("Several" in results.values() or all(x=="Few" for x in results.values())):
                    roles.add("tubular_sediment")
    # A rise relative to a retrieved historical value may support concern;
    # the date is not a proven acute injury interval. No KDIGO stage inferred.
    if len(prior)==1 and any(v-next(iter(prior))>=15 for _,v in creatinine):
        roles.add("creatinine_change")
    # Only genuinely distinct collection times can support a serial change.
    if any(t2>t1 and v2-v1>=10 for t1,v1 in creatinine for t2,v2 in creatinine):
        roles.add("creatinine_change")
    return roles


def grade(play,submission,catalog):
    model=play["_private_case"]["clinical_model"]
    truth=set(diagnoses(model))
    selected={submission["leading_diagnosis"],*submission["concurrent_diagnoses"]}
    cited=set(submission["cited_evidence_ids"])
    evidence=play["clinical"]["evidence"]
    roles=evidence_roles([e for e in evidence if e["id"] in cited],model["sex"])
    impairment=("raised creatinine or a visible creatinine change in the fictional records",
                {"raised_creatinine","creatinine_change"})
    pathways={
        "renal_dysfunction_unspecified":[impairment],
        "volume_depletion":[impairment,("compatible subjective reduced intake or recent illness",{"volume_history"}),
                            ("dry mucous membranes on examination",{"dry_mucosa"})],
        "acute_tubular_injury":[impairment,("compatible written urine sediment markers",{"tubular_sediment"})],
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
    required={"chemistry","prior_creatinine","urine_sediment"}
    status="correct" if selected==truth else "partial" if selected&truth else "incorrect"
    if ("renal_dysfunction_unspecified" in selected and selected<=supported
            and selected<=truth|{"renal_dysfunction_unspecified"} and not truth<=supported):
        status="appropriate_uncertainty"
    explanation=[]
    if model["volume_depletion"]:
        explanation.append("In this fictional latent model, the volume-related hypoperfusion drive reduces effective clearance.")
    if model["acute_tubular_injury"]:
        explanation.append("The modeled tubular impairment independently reduces remaining clearance capacity.")
    explanation.append("Creatinine accumulates over time after clearance changes; urine flow and urea are separate quantities. None identifies a cause alone.")
    return {"rubric_version":RUBRIC,"submitted_at_ms":submission["submitted_at_ms"],
        "reference_diagnoses":[d for d in catalog if d in truth],"reference_explanation":explanation,
        "dimensions":{
            "diagnostic_accuracy":{"status":status,"missed":sorted(truth-selected),"outside_reference":sorted(selected-truth)},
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
                "interpretation":"These are compatible fictional observations, not validated cause criteria. A prior chart result does not establish recent onset."},
            "reasoning":{"status":"recorded_unassessed" if submission.get("reasoning") else "not_recorded"}},
        "key_evidence":[{"item_id":e["id"],"observation":e["label"],"cited":e["id"] in cited,
                         "supports":e["supports"]} for e in evidence],
        "uncertainty":{"scope":"Fictional bounded teaching model; free-text reasoning is not automatically assessed.",
            "cause":"No measured GFR, timed urine output, renal imaging, obstruction assessment, definitive histology, medication effect, or treatment model is represented.",
            "interpretation":"History and sediment findings overlap between profiles. The latent reference components are not proven by a single test."},
        "sources":[{"title":"Creatinine kinetics and acute kidney injury definition","url":"https://pubmed.ncbi.nlm.nih.gov/19244578/"},
                   {"title":"Urine microscopy for differential diagnosis of AKI","url":"https://pubmed.ncbi.nlm.nih.gov/18784207/"},
                   {"title":"Diagnostic performance of BUN to creatinine ratio","url":"https://pubmed.ncbi.nlm.nih.gov/28545421/"},
                   {"title":"Additional role of urine output in AKI definition","url":"https://pubmed.ncbi.nlm.nih.gov/21712492/"}]}
