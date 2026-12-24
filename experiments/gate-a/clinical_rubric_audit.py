"""Audit diagnostic rubric behavior on fictional authority-generated encounters.

This deliberately uses developer-only test access to a fresh temporary database
per case, never the application's database. Alternate submissions are evaluated
without mutating the play; one is committed through the normal authority and
read back after restart. No clinical data, model API calls, or claims of
clinically validated reasoning.
"""
from __future__ import annotations

import argparse
from collections import Counter,defaultdict
from contextlib import closing
from itertools import combinations
import json
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2] if Path(__file__).parent.name=="gate-a" else Path.cwd()
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/"experiments/gate-a"))
from contracts.platform_v1 import canonical_sha256
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import patient_state as patient

SCHEMA="fictional-rubric-audit/1"

def _scope(version,seed):
    if (type(version) is not str or version not in patient.SUPPORTED_MODELS|set(clinical.PRACTICE_VERSIONS)
        or type(seed) is not int or not 0<=seed<=2**31-1):
        raise ValueError("invalid fictional case scope")

def _metrics(feedback):
    dims=feedback["dimensions"]
    return {"accuracy":dims["diagnostic_accuracy"]["status"],
            "binding":dims["evidence_binding"]["status"],
            "workup":dims["test_selection"]["status"]}

def run_case(version,seed,*,comprehensive_history=False):
    _scope(version,seed)
    practice=version in clinical.PRACTICE_VERSIONS
    case=clinical.make_practice_case(seed,version) if practice else clinical.make_case(seed,version)
    model=case["clinical_model"]
    truth=clinical.diagnoses(model)
    if not 1<=len(truth)<=3:
        raise ValueError("generated reference cannot be represented in submission contract")
    with tempfile.TemporaryDirectory(prefix="fictional-rubric-audit-") as temp:
        path=Path(temp)/"fixture.sqlite3"
        authority=SQLiteAuthority(path,player_safe=True)
        actor=Actor("synthetic-rubric-learner")
        serial=0
        def send(target,revision,kind,payload):
            nonlocal serial
            serial+=1
            r=authority.execute(actor,Command(f"audit-{serial}",target,revision,kind,payload))
            if r.status!="committed":
                raise RuntimeError(f"Fictional {version} seed {seed}: {kind} {r.status}")
            return r
        gen=send("catalog",None,"generate_clinical_case",{"seed":seed,**({"practice_version":version} if practice else {"model_version":version})})
        send("case:"+gen.data["case_id"],None,"start_playthrough",{"playthrough_id":"synthetic-play"})
        def act(kind,payload):
            current=authority.project(actor,"synthetic-play")
            return send("synthetic-play",current.revision,kind,payload)
        act("ask_patient",{"question":"What brings you in today?"})
        for exam in clinical.examinations_for(model):
            act("clinical_examine",{"exam_id":exam})
        for panel in clinical.investigations_for(model):
            act("order_clinical_investigation",{"test_id":panel})
        act("wait",{"duration_ms":7200000})
        public=authority.project(actor,"synthetic-play")
        if public.status!="active":
            raise RuntimeError("fictional encounter did not project active")
        baseline_evidence=[item["id"] for item in public.data["clinical"]["evidence"]]
        if comprehensive_history:
            # Standardized, public question script; not a truth-dependent
            # attempt to select just the favorable history answers.
            act("ask_patient",{"question":"Any cough, fever, chest pain, shortness of breath, fatigue, phlegm, bleeding, urination, thirst, fluid intake, diet, medications, smoking, previous conditions, travel, when did it start, and what brings you in?"})
            questions={
                patient.COMPOSED_MODEL:["Have you had joint pain or morning stiffness?"],
                patient.VARIED_MODEL:["Have you had joint pain or morning stiffness?"],
                patient.MULTISYSTEM_MODEL:["Have you had joint pain or morning stiffness?","Have you been drinking less than usual?"],
                patient.RESPIRATORY_MODEL:["Have you had wheezing or asthma before?"],
                patient.ACID_BASE_MODEL:["Have you been diagnosed with diabetes? Have you been feeling sick?"],
                patient.RENAL_MODEL:["Have you been passing less urine or drinking less?"],
                patient.CARDIAC_MODEL:["Are you more breathless when lying flat?"],
                patient.CARDIORENAL_MODEL:["Are you more breathless when lying flat? Have you been passing less urine?"],
                patient.HEPATIC_MODEL:["Have you had nausea, itching, dark urine, pale stool, jaundice or abdominal discomfort?"],
                patient.WATER_BALANCE_MODEL:["Have you had nausea, headache, confusion or vomiting and diarrhoea?"],
                patient.ADRENAL_MODEL:["Have you had nausea, confusion, weight loss, skin darkening or salt cravings?"],
                patient.THYROID_MODEL:["Have you felt unusually hot or cold, had weight changes, palpitations, bowel changes, trouble sleeping or concentrating?", "Have you had a separate recent illness or tremor in your hands?"],
                patient.NUTRITION_MODEL:["Have you had tingling in your hands or feet, trouble with balance, difficulty concentrating, or a sore tongue?"],
            }
            for question in questions.get(model["version"],[]):
                act("ask_patient",{"question":question})
            public=authority.project(actor,"synthetic-play")
        evidence=[item["id"] for item in public.data["clinical"]["evidence"]]
        if not set(baseline_evidence)<=set(evidence):
            raise RuntimeError("interview lost previously released evidence")
        catalog=[item["id"] for item in public.data["clinical"]["diagnosis_catalog"]]
        with closing(authority._connect()) as con:
            play=authority._load_state(con)["plays"]["synthetic-play"]
        baseline=canonical_sha256(play)
        def payload(selected,ids):
            return {"leading_diagnosis":selected[0],"differential":[selected[0]],
                    "concurrent_diagnoses":selected[1:],"evidence_ids":ids}
        def result(selected,ids):
            submitted=clinical.validate_submission(play,payload(selected,ids))
            return clinical.grade(play,submitted)
        no_cite=_metrics(result(truth,[]))
        baseline_metrics=_metrics(result(truth,baseline_evidence))
        full=result(truth,evidence);full_metrics=_metrics(full)
        # Enumerate only choices actually identified as supported by visible
        # cited evidence. This measures opportunity for a reasoned broad or
        # partial conclusion, not an instruction to guess hidden truth.
        supported=[d for d in full["dimensions"]["evidence_binding"].get("supported_diagnoses",[]) if d in catalog]
        supported=list(dict.fromkeys(supported))
        possible_uncertainty=False;possible_partial=False;possible_supported=False
        for size in range(1,min(3,len(supported))+1):
            for selected in combinations(supported,size):
                metrics=_metrics(result(list(selected),evidence))
                if metrics["binding"]!="supported":continue
                possible_supported=True
                if metrics["accuracy"]=="appropriate_uncertainty":possible_uncertainty=True
                if metrics["accuracy"]=="partial":possible_partial=True
        # Exclude labels that can be intentionally normalized to a broad
        # cardiac reference. Prefer clearly unrelated union labels.
        focused=set(clinical.diagnosis_catalog_for(model))
        wrong_candidates=[d for d in catalog if d!=clinical.DEFER and d not in truth and d not in focused]
        wrong_candidates+= [d for d in ("pneumonia","iron_deficiency_anemia","hyperglycemia","volume_depletion","asthma")
                            if d in catalog and d not in truth and d not in wrong_candidates]
        if not wrong_candidates:
            raise ValueError("no distinguishable wrong-label candidate in authored catalog")
        wrong_label=wrong_candidates[0]
        wrong=_metrics(result([wrong_label],evidence))
        deferral=(result(["unresolved_assessment"],evidence)["dimensions"]["diagnostic_accuracy"]["status"]
                  if "unresolved_assessment" in catalog else None)
        uncited_deferral=(result([clinical.DEFER],[])["dimensions"]["diagnostic_accuracy"]["status"]
                          if clinical.DEFER in catalog else None)
        alternatives=[label for label in catalog if label!=clinical.DEFER and label not in truth]
        alternative_uncited=0; alternative_correct=0; unrelated_supported=0; supported_alternatives=0
        for label in alternatives:
            absent=_metrics(result([label],[]))
            cited=_metrics(result([label],evidence))
            if absent["binding"]!="none_cited":alternative_uncited+=1
            if cited["accuracy"]=="correct":alternative_correct+=1
            if cited["binding"]=="supported":
                supported_alternatives+=1
                if label not in focused:unrelated_supported+=1
        rejected=False
        try:clinical.validate_submission(play,payload(truth,["not-a-released-evidence-id"]))
        except ValueError:rejected=True
        unchanged=baseline==canonical_sha256(play)
        act("submit_diagnosis",payload(truth,evidence))
        committed=authority.project(actor,"synthetic-play")
        restore=SQLiteAuthority(path,player_safe=True).project(actor,"synthetic-play")
        restored=(committed.status==restore.status=="encounter_complete"
                  and committed.data["debrief"]==restore.data["debrief"]==full)
        issues=[]
        if no_cite["accuracy"]!="correct":issues.append("reference_selection_without_citation_not_correct")
        if no_cite["binding"]!="none_cited":issues.append("uncited_evidence_counted")
        if full_metrics["accuracy"]!="correct":issues.append("reference_selection_with_citation_not_correct")
        if full_metrics["workup"]!="core_released":issues.append("all_offered_investigations_not_core_released")
        if wrong["accuracy"]=="correct":issues.append("nonreference_label_marked_correct")
        if wrong_label not in focused and wrong["binding"]=="supported":
            issues.append("unmodeled_cross_family_label_supported")
        if uncited_deferral=="appropriate_uncertainty":issues.append("uncited_deferral_credited")
        if alternative_uncited:issues.append("alternative_uncited_evidence_counted")
        if alternative_correct:issues.append("alternative_single_label_marked_correct")
        if unrelated_supported:issues.append("alternative_outside_focused_catalog_supported")
        if not rejected:issues.append("unreleased_evidence_not_rejected")
        if not unchanged:issues.append("hypothetical_submission_mutated_state")
        if not restored:issues.append("committed_restored_feedback_differs")
        return {"version":version,"family":model["version"],"seed":seed,
                "correct_without_evidence":no_cite,"correct_with_evidence":full_metrics,
                "baseline_with_evidence":baseline_metrics,"additional_history_items":len(evidence)-len(baseline_evidence),
                "wrong_with_evidence":wrong,"wrong_label_outside_focused_catalog":wrong_label not in focused,
                "any_supported_conclusion":possible_supported,
                "appropriate_uncertainty_available":possible_uncertainty,
                "supported_partial_available":possible_partial,
                "reference_not_fully_supported":full_metrics["binding"]!="supported",
                "supported_labels":sorted(supported),
                "missing_reference_labels":sorted(set(truth)-set(supported)),
                "deferral_status":deferral,"uncited_deferral_status":uncited_deferral,
                "alternative_choices_tested":len(alternatives),
                "alternative_uncited_binding_violations":alternative_uncited,
                "alternative_correct_violations":alternative_correct,
                "alternative_outside_focused_supported":unrelated_supported,
                "supported_alternatives":supported_alternatives,
                "invalid_evidence_rejected":rejected,"restored_same_feedback":restored,"issues":issues}

def audit(scope,*,comprehensive_history=False,include_review_candidates=False):
    if type(include_review_candidates) is not bool:
        raise ValueError("invalid review candidate option")
    scope=list(scope)
    if not 1<=len(scope)<=1000:
        raise ValueError("invalid fictional audit count")
    for item in scope:
        if not isinstance(item,(tuple,list)) or len(item)!=2:
            raise ValueError("invalid fictional audit scope")
        _scope(*item)
    if len(set(map(tuple,scope)))!=len(scope):
        raise ValueError("duplicate fictional case scope")
    groups=defaultdict(Counter);issues=[];review_candidates=[]
    for version,seed in scope:
        row=run_case(version,seed,comprehensive_history=comprehensive_history);counter=groups[version,row["family"]];counter["cases"]+=1
        for scenario in ("correct_without_evidence","correct_with_evidence","baseline_with_evidence","wrong_with_evidence"):
            for dimension,status in row[scenario].items():
                counter[scenario+":"+dimension+":"+status]+=1
        for key in ("additional_history_items","alternative_choices_tested","alternative_uncited_binding_violations","alternative_correct_violations",
                    "alternative_outside_focused_supported","supported_alternatives"):
            counter[key]+=row[key]
        if row["reference_not_fully_supported"]:
            counter["reference_not_fully_supported"]+=1
            if row["appropriate_uncertainty_available"]:counter["ambiguous_appropriate_uncertainty_available"]+=1
            if row["supported_partial_available"]:counter["ambiguous_supported_partial_available"]+=1
            if not row["any_supported_conclusion"]:counter["ambiguous_no_supported_conclusion"]+=1
        if row["deferral_status"] is not None:counter["deferral_status:"+row["deferral_status"]]+=1
        if row["wrong_label_outside_focused_catalog"]:counter["wrong_label_outside_focused_catalog"]+=1
        if row["invalid_evidence_rejected"]:counter["invalid_evidence_rejected"]+=1
        if row["restored_same_feedback"]:counter["restored_same_feedback"]+=1
        if row["issues"]:issues.append({"version":version,"seed":seed,"issues":row["issues"]})
        if include_review_candidates and (row["reference_not_fully_supported"] or row["issues"]):
            # This is a developer-only reproduction coordinate, not a player
            # projection. No raw case values, dialogue, private state or IDs.
            review_candidates.append({"version":version,"family":row["family"],"seed":seed,
                "reference_binding":row["correct_with_evidence"]["binding"],
                "baseline_binding":row["baseline_with_evidence"]["binding"],
                "missing_reference_labels":row["missing_reference_labels"],
                "supported_labels":row["supported_labels"],
                "any_supported_conclusion":row["any_supported_conclusion"],
                "appropriate_uncertainty_available":row["appropriate_uncertainty_available"],
                "supported_partial_available":row["supported_partial_available"],
                "deferral_status":row["deferral_status"],"issues":row["issues"]})
    return {"schema":SCHEMA,"scope":"Generated fictional cases and disposable authority databases only",
            "cases":len(scope),"comprehensive_history":comprehensive_history,"groups":[{"version":v,"family":f,**dict(sorted(c.items()))} for (v,f),c in sorted(groups.items())],
            "issues":issues,**({"review_candidates":review_candidates} if include_review_candidates else {}),"limitations":["Authored rubric invariants, not clinical validity or diagnostic performance.",
                "Correct selected reference does not guarantee observable evidence.",
                "Plausible nonreference diagnoses can have compatible findings; only absent cross-family pathways must not support them.",
                "Older saved rubric versions are separately tested for immutable restoration."]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed-count",type=int,default=3)
    parser.add_argument("--comprehensive-history",action="store_true")
    parser.add_argument("--include-review-candidates",action="store_true",
                        help="Include synthetic reproduction seeds and missing/supported labels for ambiguous cases; developer-only.")
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    if not 1<=args.seed_count<=25:parser.error("seed count must be 1..25")
    scope=[(v,s) for v in sorted(patient.SUPPORTED_MODELS) for s in range(args.seed_count)]
    for version in clinical.PRACTICE_VERSIONS:
        for family in clinical.practice_families(version):
            seed=next(s for s in range(500) if clinical.make_practice_case(s,version)["clinical_model"]["version"]==family)
            scope.append((version,seed))
    report=audit(scope,comprehensive_history=args.comprehensive_history,
                 include_review_candidates=args.include_review_candidates)
    with args.output.open("x",encoding="utf-8") as file:json.dump(report,file,indent=2,ensure_ascii=True,allow_nan=False);file.write("\n")
    print(f"{report['cases']} fictional cases, {len(report['issues'])} cases with invariant findings")
    if report["issues"]:raise SystemExit(1)
if __name__=="__main__":main()
