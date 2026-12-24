"""Fictional hepatobiliary assessment: visible marker pathways, not etiology."""
from __future__ import annotations

import clinical_laboratory as lab
import patient_state as patient
import hepatic_pathology as mechanism

RUBRIC="adult-hepatic-rubric/1"
BROAD="liver_injury_unspecified"
DIAGNOSES={mechanism.CELLULAR:"Hepatocellular injury (modeled contributor)",
           mechanism.EXCRETION:"Impaired biliary excretion (modeled contributor)",
           BROAD:"Liver biochemistry abnormality, cause unspecified"}
from hepatic_evidence import (ENZYME_LABEL,BILIRUBIN_LABEL,PANELS,ICTERUS,TENDERNESS,
                              ENZYMES,BILIRUBIN,evidence_roles)


def _value(values,key):
    record=values["state."+key]
    if record.get("status")!="known" or record.get("owner")!=patient.OWNER or record.get("unit")!=patient.UNITS["state."+key]:
        raise ValueError("unavailable hepatobiliary observation")
    return record["value"]


def diagnoses(model):
    return [k for k in (mechanism.CELLULAR,mechanism.EXCRETION) if model[k]]


def vitals(values):
    return {"temperature_c":_value(values,"temperature"),"respiratory_rate":_value(values,"respiratory_rate"),
            "spo2_percent":_value(values,"oxygen_saturation"),"heart_rate":_value(values,"heart_rate"),
            "blood_pressure":f'{_value(values,"systolic_pressure")}/{_value(values,"diastolic_pressure")}'}


def examine(values,exam_id):
    if exam_id=="general":
        present=_value(values,"scleral_icterus")=="present"
        return {"findings":[ICTERUS if present else "No definite scleral icterus seen."],
                "vitals":vitals(values)},[BROAD] if present else []
    if exam_id=="abdomen":
        present=_value(values,"ruq_tenderness")=="present"
        return {"findings":[TENDERNESS if present else "No definite right upper quadrant tenderness."]},[BROAD] if present else []
    raise ValueError("unavailable hepatobiliary examination")


def report(model,values,panel,annotate,*,measured_body=None):
    if panel not in PANELS:
        raise ValueError("unavailable hepatobiliary investigation")
    body=(lab.measure(values,model["sex"],annotate=annotate,panel=panel,model_version=model["version"])
          if measured_body is None else measured_body)
    roles=evidence_roles([{"kind":"investigation","label":PANELS[panel]["label"],"body":body}])
    supports=[]
    if roles&{"abnormal_liver_enzymes","raised_bilirubin"}:
        supports.append(BROAD)
    if "compatible_cellular_pattern" in roles:
        supports.append(mechanism.CELLULAR)
    if roles&{"compatible_excretory_enzymes","direct_predominant_bilirubin"}:
        supports.append(mechanism.EXCRETION)
    return body,supports


def grade(play,submission,catalog):
    model=play["_private_case"]["clinical_model"]
    truth=set(diagnoses(model))
    selected={submission["leading_diagnosis"],*submission["concurrent_diagnoses"]}
    cited=set(submission["cited_evidence_ids"])
    evidence=play["clinical"]["evidence"]
    roles=evidence_roles([e for e in evidence if e["id"] in cited])
    pathways={
        BROAD:[("abnormal liver enzymes or elevated bilirubin",{"abnormal_liver_enzymes","raised_bilirubin"})],
        mechanism.CELLULAR:[("raised ALT with a compatible relative enzyme pattern",{"compatible_cellular_pattern"})],
        mechanism.EXCRETION:[("compatible ALP and GGT changes",{"compatible_excretory_enzymes"}),
                             ("direct-predominant raised bilirubin",{"direct_predominant_bilirubin"})],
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
    if mechanism.CELLULAR in truth:
        explanation.append("The fictional cellular-injury component raises the modeled aminotransferases. Impaired biliary excretion can also raise them.")
    if mechanism.EXCRETION in truth:
        explanation.append("The fictional excretion component changes ALP, GGT and the shared bilirubin-clearance proxy.")
    explanation.append("The ALT/ALP ratio summarizes simultaneous released enzymes; it is not an independent test and does not identify a cause. Direct plus indirect bilirubin equals the released total.")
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
                "interpretation":"These are fictional compatible marker pathways, not clinical diagnostic criteria. A mixed enzyme pattern does not prove two independent causes."},
            "reasoning":{"status":"recorded_unassessed" if submission.get("reasoning") else "not_recorded"}},
        "key_evidence":[{"item_id":e["id"],"observation":e["label"],"cited":e["id"] in cited,"supports":e["supports"]} for e in evidence],
        "uncertainty":{"scope":"Fictional teaching model; free-text reasoning is not automatically assessed.",
            "cause":"Viral, drug, autoimmune, stone, anatomical obstruction and synthetic liver failure causes are not modeled or excluded. No validated functional or imaging assessment is available.",
            "interpretation":"Enzyme patterns and bilirubin are overlapping observations; symptoms and examination are not proof of a specific process."},
        "sources":[{"title":"Prospective DILIN study of liver-injury features","url":"https://pmc.ncbi.nlm.nih.gov/articles/PMC4446235/"},
                   {"title":"Histological findings and biochemical patterns in liver injury","url":"https://pmc.ncbi.nlm.nih.gov/articles/PMC3946736/"},
                   {"title":"Marked ALT elevation in choledocholithiasis","url":"https://pubmed.ncbi.nlm.nih.gov/31479284/"},
                   {"title":"Clinical detection of scleral icterus","url":"https://pubmed.ncbi.nlm.nih.gov/9271910/"},
                   {"title":"Human cholestatic itch and bile acid receptor","url":"https://pubmed.ncbi.nlm.nih.gov/31500698/"}]}
