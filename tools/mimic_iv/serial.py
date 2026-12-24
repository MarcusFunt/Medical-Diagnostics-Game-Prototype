"""Read-only, same-admission serial aggregate audit for public demo panels.

Time-separated measurements are descriptive hospital observations, not
untreated pathology trajectories, causal estimates or clinical advice.
"""
from collections import defaultdict
from datetime import timedelta
from statistics import median

from .paired import _read_complete_panels, _first, _quantile, MIN_SUMMARY

SCHEMA="mimic-serial-panel-audit/1"


def _stats(values):
    if len(values)<MIN_SUMMARY:return None
    return {"min":min(values),"p25":_quantile(values,.25),"median":median(values),
            "p75":_quantile(values,.75),"max":max(values)}


def _measure(pairs,key,unit):
    complete=[];baseline_only=followup_only=neither=0
    for _,_,before,after in pairs:
        left,right=before[key],after[key]
        if left is not None and right is not None:complete.append((left,right))
        elif left is not None:baseline_only+=1
        elif right is not None:followup_only+=1
        else:neither+=1
    return {"unit":unit,"paired_n":len(complete),"baseline_only_n":baseline_only,
            "followup_only_n":followup_only,"neither_n":neither,
            "minimum_summary_subjects":MIN_SUMMARY,
            "baseline":_stats([left for left,_ in complete]),
            "followup":_stats([right for _,right in complete]),
            "delta":_stats([right-left for left,right in complete])}


def serial_panel_audit(path,kind,prefixes=(),*,baseline_hours=24,min_gap_hours=6,max_gap_hours=24):
    """Select earliest unambiguous complete baseline and follow-up within one admission."""
    if (any(type(x) is not int for x in (baseline_hours,min_gap_hours,max_gap_hours))
            or not 1<=baseline_hours<=168 or not 1<=min_gap_hours<=max_gap_hours
            or baseline_hours+max_gap_hours>168):
        raise ValueError("Invalid serial cohort time windows")
    context=_read_complete_panels(path,kind,prefixes,baseline_hours+max_gap_hours)
    admissions=context["admissions"];by_admission=context["by_admission"]
    by_subject=defaultdict(list)
    missing_baseline=ambiguous_baseline=missing_followup=ambiguous_followup=eligible=0
    for hadm,(subject,admitted) in admissions.items():
        panels=by_admission.get(hadm,[])
        candidates=[p for p in panels if admitted is not None and p[0]-admitted<=timedelta(hours=baseline_hours)]
        if not candidates:
            missing_baseline+=1;continue
        baseline=_first(candidates)
        if baseline is None:
            ambiguous_baseline+=1;continue
        later=[p for p in panels if timedelta(hours=min_gap_hours)<=p[0]-baseline[0]<=timedelta(hours=max_gap_hours)]
        if not later:
            missing_followup+=1;continue
        follow=_first(later)
        if follow is None:
            ambiguous_followup+=1;continue
        eligible+=1
        by_subject[subject].append((baseline[0],follow[0],baseline[1],follow[1]))
    selected=[];ambiguous_subjects=0
    for pairs in by_subject.values():
        pair=_first(pairs)
        if pair is None:ambiguous_subjects+=1
        else:selected.append(pair)
    metadata=context["metadata"]
    fields=context["fields"]
    return {
        "schema":SCHEMA,
        "source":{key:metadata[key] for key in ("dataset","dataset_version","doi","license",
                   "source_url","time_basis","schema_version") if key in metadata},
        "source_files":context["source_files"],
        "cohort":{"panel":kind,"baseline_hours_after_admission":baseline_hours,
                  "minimum_gap_hours":min_gap_hours,"maximum_gap_hours":max_gap_hours,
                  "icd_prefixes":[{"version":v,"prefix":p} for v,p in context["codes"]],
                  "all_admissions":not context["codes"]},
        "counts":{"cohort_admissions":len(admissions),"cohort_subjects":len({v[0] for v in admissions.values()}),
                  "candidate_specimens":context["candidate_specimens"],
                  "complete_specimens":sum(map(len,by_admission.values())),
                  "admissions_without_eligible_baseline":missing_baseline,
                  "ambiguous_baseline_admissions":ambiguous_baseline,
                  "admissions_without_eligible_followup":missing_followup,
                  "ambiguous_followup_admissions":ambiguous_followup,
                  "eligible_admissions":eligible,"eligible_subjects":len(by_subject),
                  "selected_subjects":len(selected),"ambiguous_first_subjects":ambiguous_subjects,
                  "rejected_specimens":dict(sorted(context["rejected"].items())),
                  "excluded_events":dict(sorted(context["excluded"].items()))},
        "measurements":{key:_measure(selected,key,spec[2]) for key,spec in fields.items()},
        "elapsed_hours":_stats([(after-before).total_seconds()/3600 for before,after,_,_ in selected]),
        "limitations":[
            "Earliest complete unambiguous baseline inside admission window, earliest unambiguous distinct eligible follow-up in the same admission within the inclusive gap window; choose one earliest paired admission per subject.",
            "Required fields each come from one linked specimen with identical chart time and exact source units. Optional analytes are compared only when valid on both draws; baseline, follow-up and delta summarize the identical paired subject subset.",
            "Values below ten distinct paired subjects are suppressed. Delta means follow-up minus baseline; median delta is not necessarily the difference of medians. Elapsed hours describe the selected timing distribution, not a standardized protocol.",
            "Hospital measurements may reflect treatment, test scheduling, ascertainment and selection. No causal inference, disease-specific trajectory fit, diagnostic performance, clinical guidance or calibration.",
            "No individual subject, admission or specimen identifiers, timestamps or raw records are exported.",
        ],
    }
