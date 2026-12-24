"""Fictional coupled cardiorenal assessment and evidence-based feedback."""
from __future__ import annotations

import cardiac_clinical as cardiac
import renal_clinical as renal
import clinical_laboratory as lab

RUBRIC="adult-cardiorenal-rubric/1"
COUPLED="cardiac_associated_renal_impairment"
BROAD_RENAL="renal_dysfunction_unspecified"
TUBULAR="acute_tubular_injury"
HEART="heart_failure"
CARDIAC_SUBTYPES=("systolic_pump_impairment","filling_pressure_impairment")
RENAL_LABEL="Renal function panel"
DIAGNOSES={**cardiac.DIAGNOSES,**renal.DIAGNOSES,
           COUPLED:"Cardiac-associated renal clearance impairment (modeled contributor)"}
WRITTEN={**cardiac.WRITTEN,**renal.WRITTEN}
RENAL_KEYS=frozenset(("potassium","serum_total_co2","creatinine","urea_nitrogen"))


def diagnoses(model):
    # The score's broad syndrome and renal relationship fit the three-choice
    # submission contract. Specific cardiac contributor labels can substitute
    # for the broad syndrome when they match the hidden fictional component.
    return [HEART,COUPLED]+([TUBULAR] if model[TUBULAR] else [])


def vitals(values):
    return cardiac.vitals(values)


def examine(values,exam_id):
    return cardiac.examine(values,exam_id)


def renal_specs():
    return tuple(spec for spec in lab.CHEMISTRY if spec[0] in RENAL_KEYS)


def report(model,values,panel,annotate,*,measured_body=None):
    if panel=="renal_function":
        body=(lab.measure(values,model["sex"],annotate=annotate,panel=panel,model_version=model["version"])
              if measured_body is None else measured_body)
        roles=lab.evidence_roles(body,model["sex"],panel)
        return body,[BROAD_RENAL] if "raised_creatinine" in roles else []
    if panel in renal.WRITTEN:
        return renal.report(model,values,panel,annotate)
    if panel=="bnp" or panel in cardiac.WRITTEN:
        return cardiac.report(model,values,panel,annotate,measured_body=measured_body)
    raise ValueError("unavailable cardiorenal investigation")


def evidence_roles(items,sex):
    # Renal panel is deliberately narrow; do not fabricate normal CMP results.
    return (cardiac.evidence_roles(items)|
            renal.evidence_roles(items,sex,current_label=RENAL_LABEL,current_specs=renal_specs()))


def _normalized(labels,model):
    return {HEART if d in CARDIAC_SUBTYPES and model[d] else d for d in labels}


def grade(play,submission,catalog):
    model=play["_private_case"]["clinical_model"]
    truth=set(diagnoses(model))
    selected={submission["leading_diagnosis"],*submission["concurrent_diagnoses"]}
    normalized=_normalized(selected,model)
    cited=set(submission["cited_evidence_ids"])
    evidence=play["clinical"]["evidence"]
    roles=evidence_roles([e for e in evidence if e["id"] in cited],model["sex"])
    congestion=("compatible physical or written radiographic congestion",{"congestion_exam","congestion_xray"})
    renal_impairment=("raised creatinine or a visible creatinine change in the fictional records",
                      {"raised_creatinine","creatinine_change"})
    heart_path=[("compatible dyspnoea history",{"compatible_history"}),congestion,
                ("BNP or an abnormal modeled echo finding",{"raised_bnp","reduced_ef","filling_clue"})]
    pathways={
        HEART:heart_path,
        CARDIAC_SUBTYPES[0]:[("reduced EF from consistent released volumes",{"reduced_ef"}),
                             ("compatible symptoms or congestion",{"compatible_history","congestion_exam","congestion_xray"})],
        CARDIAC_SUBTYPES[1]:[("compatible written filling-assessment clue",{"filling_clue"}),congestion],
        COUPLED:[*heart_path,renal_impairment],
        BROAD_RENAL:[renal_impairment],
        TUBULAR:[renal_impairment,("compatible written urine sediment",{"tubular_sediment"})],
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
    required={"bnp","echo_measurements","chest_xray","renal_function","prior_creatinine","urine_sediment"}
    status="correct" if normalized==truth else "partial" if normalized&truth or BROAD_RENAL in normalized else "incorrect"
    if (BROAD_RENAL in normalized and normalized<=truth|{BROAD_RENAL} and selected<=supported
            and not truth<=_normalized(supported,model)):
        status="appropriate_uncertainty"
    explanation=[
        "The fictional cardiac model contains "+("systolic and filling impairments." if all(model[d] for d in CARDIAC_SUBTYPES)
          else "systolic pump impairment." if model[CARDIAC_SUBTYPES[0]] else "filling impairment with preserved ejection fraction."),
        "The same cardiac state drives the renal clearance proxy through independent forward-output and congestion susceptibility terms. This is a modeled causal connection, not proof of clinical cardiorenal causation.",
        "Renal clearance changes and creatinine accumulation are distinct; a concentration need not immediately reflect the new clearance. The cardiac state owns blood pressure, heart rate and oxygenation.",
    ]
    if model[TUBULAR]:
        explanation.append("An additional independent tubular contributor reduces remaining renal clearance capacity.")
    else:
        explanation.append("There is no separately selected tubular injury component in this fictional case. Functional clearance changes do not imply tubular injury.")
    return {"rubric_version":RUBRIC,"submitted_at_ms":submission["submitted_at_ms"],
        "reference_diagnoses":[d for d in catalog if d in truth],"reference_explanation":explanation,
        "dimensions":{
            "diagnostic_accuracy":{"status":status,"missed":sorted(truth-normalized),"outside_reference":sorted(normalized-truth)},
            "differential_quality":{"status":"covers_reference" if truth<=_normalized(
                set(submission["differential"])|set(submission["concurrent_diagnoses"]),model) else "partial",
                "ranked":submission["differential"]},
            "test_selection":{"status":"core_released" if required<=released else "incomplete",
                "required":sorted(required),"ordered":sorted(ordered),"released":sorted(released),
                "missing_released":sorted(required-released)},
            "evidence_binding":{"status":"none_cited" if not cited else "supported" if selected<=supported
                else "partial" if selected&supported else "insufficient","cited_count":len(cited),
                "supported_diagnoses":sorted(supported),"missing_diagnoses":sorted(selected-supported),
                "cited_findings":cited_findings,"missing_findings":missing_findings,
                "interpretation":"These are fictional compatible marker pathways, not validated criteria. Coexisting cardiac and renal abnormalities do not prove their causal direction; creatinine alone does not establish tubular injury."},
            "reasoning":{"status":"recorded_unassessed" if submission.get("reasoning") else "not_recorded"}},
        "key_evidence":[{"item_id":e["id"],"observation":e["label"],"cited":e["id"] in cited,"supports":e["supports"]} for e in evidence],
        "uncertainty":{"scope":"Fictional bounded teaching model; free-text reasoning is not automatically assessed.",
            "cause":"No clinically calibrated cardiac or renal hemodynamics, measured venous pressure, eGFR, treatment response, echo pixels or timed urine-output collection.",
            "interpretation":"The model is one-way cardiac-to-renal coupling over a bounded interval, not a fully coupled cardiovascular-renal physiology or confirmation of real clinical cause."},
        "sources":[{"title":"Venous congestion and worsening renal function in advanced decompensated heart failure","url":"https://pubmed.ncbi.nlm.nih.gov/19215833/"},
                   {"title":"Central haemodynamics and measured renal function in advanced heart failure","url":"https://pubmed.ncbi.nlm.nih.gov/35611889/"},
                   {"title":"Uncoupling of renal dysfunction and injury in cardiorenal syndrome","url":"https://pubmed.ncbi.nlm.nih.gov/25386851/"},
                   {"title":"Absence of tubular injury in many acute heart failure cases with renal impairment","url":"https://pubmed.ncbi.nlm.nih.gov/39421939/"}]}
