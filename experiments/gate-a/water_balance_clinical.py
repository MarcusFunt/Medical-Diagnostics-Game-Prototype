"""Fictional sodium/water balance case reports and conservative evidence rubric."""
from __future__ import annotations
import patient_state as patient
import clinical_laboratory as lab
import water_balance_pathology as mechanism
from water_balance_evidence import (SERUM_LABEL,URINE_LABEL,PANELS,DRY,SLOWED,LOSS,LOW_INTAKE,
                                    SERUM,URINE,evidence_roles)

RUBRIC="adult-water-balance-rubric/1"
BROAD="hypotonic_sodium_imbalance_unspecified"
DIAGNOSES={mechanism.SOLUTE_LOSS:"Extrarenal solute loss (modeled contributor)",
           mechanism.WATER_RETENTION:"Water-retention component (modeled contributor)",
           BROAD:"Low sodium with reduced effective osmolarity, cause unspecified"}


def _value(values,key):
    record=values["state."+key]
    if record.get("status")!="known" or record.get("owner")!=patient.OWNER or record.get("unit")!=patient.UNITS["state."+key]:
        raise ValueError("unavailable water-balance observation")
    return record["value"]


def diagnoses(model):
    return [k for k in (mechanism.SOLUTE_LOSS,mechanism.WATER_RETENTION) if model[k]]


def vitals(values):
    return {"temperature_c":_value(values,"temperature"),"respiratory_rate":_value(values,"respiratory_rate"),
            "spo2_percent":_value(values,"oxygen_saturation"),"heart_rate":_value(values,"heart_rate"),
            "blood_pressure":f'{_value(values,"systolic_pressure")}/{_value(values,"diastolic_pressure")}'}


def examine(values,exam_id):
    if exam_id=="general":
        dry=_value(values,"dry_mucosa")=="present"
        slow=_value(values,"slowed_responses")=="present"
        return {"findings":[DRY if dry else "Mucous membranes do not appear dry.",
                            SLOWED if slow else "No definite slowing of responses observed."],
                "vitals":vitals(values)},[mechanism.SOLUTE_LOSS] if dry else []
    raise ValueError("unavailable water balance examination")


def report(model,values,panel,annotate,*,measured_body=None):
    if panel not in PANELS:
        raise ValueError("unavailable water balance investigation")
    body=(lab.measure(values,model["sex"],annotate=annotate,panel=panel,model_version=model["version"])
          if measured_body is None else measured_body)
    # A single serum result supports only the broad pattern, never cause.
    roles=evidence_roles([{"kind":"investigation","label":PANELS[panel]["label"],"body":body,"source_ms":0}])
    return body,[BROAD] if "compatible_low_effective_osmolarity" in roles else []


def grade(play,submission,catalog):
    model=play["_private_case"]["clinical_model"]
    truth=set(diagnoses(model))
    selected={submission["leading_diagnosis"],*submission["concurrent_diagnoses"]}
    cited=set(submission["cited_evidence_ids"])
    evidence=play["clinical"]["evidence"]
    roles=evidence_roles([e for e in evidence if e["id"] in cited])
    low=("low sodium and calculated low effective osmolarity",{"compatible_low_effective_osmolarity"})
    pathways={
        BROAD:[low],
        mechanism.SOLUTE_LOSS:[low,("paired concentrated urine with lower sodium concentration",{"paired_low_urine_sodium"}),
                              ("compatible loss/intake report or dry mucosa",{"loss_history","dry_mucosa"})],
        mechanism.WATER_RETENTION:[low,("paired concentrated urine with higher sodium concentration",{"paired_higher_urine_sodium"})],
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
    required=set(PANELS)
    specific=selected-{BROAD}
    status="correct" if specific==truth else "partial" if selected&truth or BROAD in selected else "incorrect"
    if (BROAD in selected and selected<=truth|{BROAD} and selected<=supported and not truth<=supported):
        status="appropriate_uncertainty"
    explanation=[]
    if mechanism.SOLUTE_LOSS in truth:
        explanation.append("The fictional solute-loss drive reduces the exchangeable-solute proxy more than body water and has an associated volume-deficit response.")
    if mechanism.WATER_RETENTION in truth:
        explanation.append("The fictional water-retention drive increases water in the shared solute/water model and lowers sodium concentration without requiring equivalent solute loss.")
    explanation.append("Both components can produce concentrated spot urine. The urine sodium ranges overlap, and effective osmolarity excludes urea in this simplified calculation.")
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
                "interpretation":"These are fictional compatible marker pathways, not validated clinical criteria. Spot urine markers are overlapping and paired by collection time, and do not establish SIADH."},
            "reasoning":{"status":"recorded_unassessed" if submission.get("reasoning") else "not_recorded"}},
        "key_evidence":[{"item_id":e["id"],"observation":e["label"],"cited":e["id"] in cited,"supports":e["supports"]} for e in evidence],
        "uncertainty":{"scope":"Fictional teaching model; free-text reasoning is not automatically assessed.",
            "cause":"No thyroid, adrenal, diuretic, pseudohyponatraemia, hyperglycaemic, renal salt-wasting or other excluded-cause workup. No definitive SIADH or real volume diagnosis.",
            "interpretation":"Calculated and separately authored osmolality outputs have different units and limitations. No treatment, neurological progression, measured hormone level or correction-rate calculation is modeled."},
        "sources":[{"title":"Urine sodium in SIADH versus hypovolemic hyponatremia","url":"https://pubmed.ncbi.nlm.nih.gov/21218377/"},
                   {"title":"Fractional uric acid and differential diagnosis of hyponatremia","url":"https://pubmed.ncbi.nlm.nih.gov/18477658/"},
                   {"title":"Comparison of calculated serum osmolality methods","url":"https://pubmed.ncbi.nlm.nih.gov/16006260/"},
                   {"title":"Comparison of measured and calculated osmolality","url":"https://pubmed.ncbi.nlm.nih.gov/31983046/"}]}
