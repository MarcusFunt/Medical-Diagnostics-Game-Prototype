"""Read-only, aggregate-only same-specimen laboratory coverage for public demo data.

The selected observations are hospital measurements, not untreated causal
diagnoses, validated clinical targets, clinical advice or model fitting.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import closing
from datetime import timedelta
from itertools import combinations
import math
from statistics import median

from .arterial import _prefixes, _time
from .importer import SCHEMA_VERSION, open_readonly

SCHEMA="mimic-paired-panel-audit/1"
MIN_SUMMARY=10
# key: (source item, exact source dictionary label, unit).
PANELS={
    "cbc":{
        "category":"Hematology",
        "required":{
            "hemoglobin":(51222,"Hemoglobin","g/dL"),
            "hematocrit":(51221,"Hematocrit","%"),
            "red_cells":(51279,"Red Blood Cells","m/uL"),
            "mcv":(51250,"MCV","fL"),
            "white_cells":(51301,"White Blood Cells","K/uL"),
            "platelets":(51265,"Platelet Count","K/uL"),
        },
        "optional":{
            "mch":(51248,"MCH","pg"),
            "mchc":(51249,"MCHC","g/dL"),
            "rdw":(51277,"RDW","%"),
        },
    },
    "chemistry":{
        "category":"Chemistry",
        "required":{
            "sodium":(50983,"Sodium","mEq/L"),
            "potassium":(50971,"Potassium","mEq/L"),
            "chloride":(50902,"Chloride","mEq/L"),
            "bicarbonate":(50882,"Bicarbonate","mEq/L"),
            "creatinine":(50912,"Creatinine","mg/dL"),
            "urea_nitrogen":(51006,"Urea Nitrogen","mg/dL"),
            "glucose":(50931,"Glucose","mg/dL"),
        },
        "optional":{
            "anion_gap":(50868,"Anion Gap","mEq/L"),
            "albumin":(50862,"Albumin","g/dL"),
        },
    },
}


def _number(row, unit):
    _,value,actual=row
    if actual!=unit or type(value) not in (int,float):
        return None
    # Deliberately broad data sanity guard, not a medical reference interval.
    try:
        if not math.isfinite(value) or not 0<=value<=(100 if unit=="%" else 1e6):
            return None
    except OverflowError:
        return None
    return value


def _panel(events, required, optional, eligible_times):
    rows={key:events.get(spec[0],[]) for key,spec in required.items()}
    if any(not items for items in rows.values()):
        return None,"missing_required_item"
    if any(len(items)!=1 for items in rows.values()):
        return None,"duplicate_required_item"
    times={items[0][0] for items in rows.values()}
    if len(times)!=1:
        return None,"mismatched_required_time"
    timestamp=next(iter(times))
    if timestamp not in eligible_times:
        return None,"required_time_outside_window"
    values={key:_number(items[0],required[key][2]) for key,items in rows.items()}
    if any(v is None for v in values.values()):
        return None,"invalid_required_value_or_unit"
    quality={}
    for key,(item,_,unit) in optional.items():
        items=events.get(item,[])
        value=None
        if not items:reason="missing"
        elif len(items)!=1:reason="duplicate"
        elif items[0][0]!=timestamp:reason="mismatched_time"
        else:
            value=_number(items[0],unit)
            reason="valid" if value is not None else "invalid_value_or_unit"
        values[key]=value
        quality[key]=reason
    return (timestamp,values,quality),None


def _quantile(values,fraction):
    values=sorted(values)
    i=(len(values)-1)*fraction
    lower=int(i)
    return round(values[lower]+(values[min(lower+1,len(values)-1)]-values[lower])*(i-lower),6)


def _summary(records, key, unit):
    values=[row[key] for row in records if row[key] is not None]
    summary=None
    if len(values)>=MIN_SUMMARY:
        summary={"min":min(values),"p25":_quantile(values,.25),"median":median(values),
                 "p75":_quantile(values,.75),"max":max(values)}
    return {"unit":unit,"n":len(values),"missing":len(records)-len(values),
            "minimum_summary_subjects":MIN_SUMMARY,"summary":summary}


def _pair(records,left,right):
    pairs=[(row[left],row[right]) for row in records if row[left] is not None and row[right] is not None]
    n=len(pairs)
    correlation=None
    if n>=MIN_SUMMARY:
        xmean=math.fsum(x for x,_ in pairs)/n
        ymean=math.fsum(y for _,y in pairs)/n
        xx=math.fsum((x-xmean)**2 for x,_ in pairs)
        yy=math.fsum((y-ymean)**2 for _,y in pairs)
        if xx>0 and yy>0:
            xy=math.fsum((x-xmean)*(y-ymean) for x,y in pairs)
            correlation=round(max(-1,min(1,xy/math.sqrt(xx*yy))),6)
    return {"left":left,"right":right,"n":n,"correlation":correlation,
            "minimum_summary_subjects":MIN_SUMMARY}


def _first(panels):
    earliest=min(panel[0] for panel in panels)
    matches=[p for p in panels if p[0]==earliest]
    return matches[0] if len(matches)==1 else None


def _read_complete_panels(path, kind, prefixes, hours):
    """Shared strict linked-specimen selection; developer-only, never exports rows."""
    if type(kind) is not str or kind not in PANELS or type(hours) is not int or not 1<=hours<=168:
        raise ValueError("Invalid paired cohort parameters")
    if not isinstance(prefixes,(list,tuple)):
        raise ValueError("Invalid paired cohort prefixes")
    codes=_prefixes(prefixes,hours) if prefixes else []
    if codes:
        predicate=" OR ".join("(d.icd_version=? AND UPPER(REPLACE(d.icd_code,'.','')) LIKE ?)" for _ in codes)
        parameters=[value for version,prefix in codes for value in (version,prefix+"%")]
        cte=("WITH selected AS (SELECT DISTINCT a.subject_id,a.hadm_id,a.admittime "
             "FROM diagnoses d JOIN admissions a ON a.hadm_id=d.hadm_id AND a.subject_id=d.subject_id "
             "WHERE "+predicate+") ")
    else:
        parameters=[]
        cte="WITH selected AS (SELECT subject_id,hadm_id,admittime FROM admissions) "
    panel=PANELS[kind]
    required=panel["required"]
    optional=panel["optional"]
    fields={**required,**optional}
    ids=tuple(spec[0] for spec in fields.values())
    marks=",".join("?" for _ in ids)
    excluded=Counter()
    rejected=Counter()
    groups=defaultdict(lambda:defaultdict(list))
    in_window=defaultdict(set)
    with closing(open_readonly(path)) as db:
        db.execute("BEGIN")
        metadata=dict(db.execute("SELECT key,value FROM metadata"))
        if metadata.get("schema_version")!=SCHEMA_VERSION:
            raise ValueError("Unsupported importer schema")
        dictionary={row[0]:tuple(row[1:]) for row in db.execute(
            f"SELECT itemid,label,fluid,category FROM lab_items WHERE itemid IN ({marks})",ids)}
        expected={item:(label,"Blood",panel["category"]) for item,label,_ in fields.values()}
        if dictionary!=expected:
            raise ValueError("Incompatible source item dictionary")
        source_files=[{"path":p,"sha256":h,"rows":n} for p,h,n in db.execute(
            """SELECT path,sha256,row_count FROM source_files
            WHERE path IN ('hosp/admissions.csv.gz','hosp/diagnoses_icd.csv.gz',
                           'hosp/d_labitems.csv.gz','hosp/labevents.csv.gz') ORDER BY path""")]
        admissions={hadm:(subject,_time(admitted)) for subject,hadm,admitted in db.execute(
            cte+"SELECT subject_id,hadm_id,admittime FROM selected",parameters)}
        for hadm,expected_subject,specimen,item,charttime,numeric,unit,subject in db.execute(
            cte+f"""SELECT s.hadm_id,s.subject_id,l.specimen_id,l.itemid,l.charttime,l.valuenum,l.valueuom,l.subject_id
            FROM selected s JOIN lab_events l ON l.hadm_id=s.hadm_id WHERE l.itemid IN ({marks})""",
            parameters+list(ids)):
            if subject!=expected_subject:
                excluded["wrong_subject"]+=1
                continue
            if type(specimen) is not int or specimen<=0:
                excluded["missing_specimen_id"]+=1
                continue
            admitted=admissions[hadm][1]
            timestamp=_time(charttime)
            # Preserve the linked specimen's complete observed item multiplicity.
            # Out-of-window or invalid rows cannot become samples, but dropping
            # them before uniqueness checks could manufacture a unique draw.
            key=(hadm,specimen)
            groups[key][item].append((timestamp,numeric,unit))
            if admitted is None:
                excluded["invalid_admission_time"]+=1
            elif timestamp is None:
                excluded["invalid_event_time"]+=1
            elif not timedelta(0)<=timestamp-admitted<=timedelta(hours=hours):
                excluded["outside_window"]+=1
            else:
                in_window[key].add(timestamp)
    owners=defaultdict(set)
    for hadm,specimen in groups:
        owners[specimen].add(hadm)
    by_admission=defaultdict(list)
    for (hadm,specimen),eligible_times in in_window.items():
        if len(owners[specimen])!=1:
            rejected["ambiguous_specimen_identity"]+=1
            continue
        result,reason=_panel(groups[hadm,specimen],required,optional,eligible_times)
        if reason:rejected[reason]+=1
        else:by_admission[hadm].append(result)
    return {"codes":codes,"metadata":metadata,"source_files":source_files,
            "admissions":admissions,"by_admission":by_admission,"fields":fields,
            "optional":optional,"candidate_specimens":len(in_window),
            "rejected":rejected,"excluded":excluded}


def paired_panel_audit(path, kind, prefixes=(), *, hours=24):
    """Select one earliest complete unambiguous linked panel per distinct subject."""
    context=_read_complete_panels(path,kind,prefixes,hours)
    codes=context["codes"]
    metadata=context["metadata"]
    source_files=context["source_files"]
    admissions=context["admissions"]
    by_admission=context["by_admission"]
    fields=context["fields"]
    optional=context["optional"]
    rejected=context["rejected"]
    excluded=context["excluded"]
    by_subject=defaultdict(list)
    ambiguous_admissions=0
    eligible_admissions=0
    for hadm,panels in by_admission.items():
        selected=_first(panels)
        if selected is None:ambiguous_admissions+=1
        else:
            eligible_admissions+=1
            by_subject[admissions[hadm][0]].append(selected)
    selected=[]
    ambiguous_subjects=0
    for panels in by_subject.values():
        chosen=_first(panels)
        if chosen is None:ambiguous_subjects+=1
        else:selected.append(chosen)
    values=[row[1] for row in selected]
    return {
        "schema":SCHEMA,
        "source":{key:metadata[key] for key in ("dataset","dataset_version","doi","license",
                   "source_url","time_basis","schema_version") if key in metadata},
        "source_files":source_files,
        "cohort":{"panel":kind,"hours_after_admission":hours,
                  "icd_prefixes":[{"version":v,"prefix":p} for v,p in codes],
                  "all_admissions":not codes},
        "counts":{"cohort_admissions":len(admissions),"cohort_subjects":len({v[0] for v in admissions.values()}),
                  "invalid_admission_times":sum(v[1] is None for v in admissions.values()),
                  "candidate_specimens":context["candidate_specimens"],"complete_specimens":sum(map(len,by_admission.values())),
                  "eligible_admissions":eligible_admissions,"eligible_subjects":len(by_subject),
                  "selected_subjects":len(values),"ambiguous_first_admissions":ambiguous_admissions,
                  "ambiguous_first_subjects":ambiguous_subjects,
                  "rejected_specimens":dict(sorted(rejected.items())),"excluded_events":dict(sorted(excluded.items()))},
        "measurements":{key:_summary(values,key,spec[2]) for key,spec in fields.items()},
        "paired_measurements":[_pair(values,left,right) for left,right in combinations(fields,2)],
        "optional_quality":{key:dict(sorted(Counter(row[2][key] for row in selected).items())) for key in optional},
        "numeric_guardrails":"Finite [0,100] for percentages and [0,1000000] otherwise; data sanity only, not reference intervals.",
        "limitations":[
            "Earliest complete in-window same-specimen same-chart-time panel per admission, then earliest unambiguous eligible panel per subject. Repeat admissions are not counted as independent subjects.",
            "Only linked in-window samples with unambiguous specimen ownership, exact source units and unique required items are included. Invalid/out-of-window linked rows count toward specimen uniqueness; they cannot become samples. Optional missingness, duplicate rows and incompatible units are not normalized or filled.",
            "Pearson correlations use paired selected observations only; no correlation for small or constant samples. Derived laboratory indices can be algebraically dependent, not independent evidence. Small groups below ten distinct subjects have no numerical summary.",
            "Coded admissions may be overlapping, selected, treated or unrelated to the active cause. No model calibration, population prevalence, diagnostic performance or causal inference.",
            "Source metadata and imported file checksum records are provenance, not full database revalidation. No per-person rows, identifiers or timestamps are exported.",
        ],
    }
