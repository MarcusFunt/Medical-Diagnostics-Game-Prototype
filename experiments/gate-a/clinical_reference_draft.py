"""Draft exact unit-explicit aggregate mappings. Never approve or fit a model."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[2] if Path(__file__).parent.name=="gate-a" else Path.cwd()
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"experiments/gate-a"))

from contracts.platform_v1 import canonical_sha256
import clinical_reference_comparison as comparison
from clinical_shared_panels import CBC
from clinical_laboratory import CHEMISTRY
from tools.mimic_iv.paired import PANELS, MIN_SUMMARY

SCHEMA="reference-mapping-draft-inventory/1"
SOURCE_SCHEMA="mimic-paired-panel-audit/1"
NIST_GLUCOSE="https://webbook.nist.gov/cgi/cbook.cgi?ID=50-99-7"
NIST_CREATININE="https://webbook.nist.gov/cgi/cbook.cgi?ID=60-27-5"
REQUIRED_FILES=("hosp/admissions.csv.gz","hosp/diagnoses_icd.csv.gz","hosp/d_labitems.csv.gz","hosp/labevents.csv.gz")
CBC_TARGETS={key:(name,unit) for key,name,unit,_ in CBC}
CHEM_TARGETS={key:(name,unit) for key,name,unit,_ in CHEMISTRY}

# Explicit positive linear conversions. Exact analyte and source unit must
# match; no inference from similar names or numerical values.
CONVERSIONS={
    "cbc":{
        "hemoglobin":("haemoglobin",10,"g/dL to g/L: 10 dL/L."),
        "hematocrit":("haematocrit",1,"Percent retained."),
        "mcv":("mcv",1,"fL retained."),
        "white_cells":("white_cells",1,"Thousand cells per microlitre = 10^9 cells/L."),
        "platelets":("platelets",1,"Thousand cells per microlitre = 10^9 cells/L."),
        "mch":("mch",1,"pg retained."),
        "mchc":("mchc",10,"Explicit g/dL to g/L only; source percent excluded."),
    },
    "chemistry":{
        "sodium":("sodium",1,"mEq/L equals mmol/L for monovalent sodium ions."),
        "potassium":("potassium",1,"mEq/L equals mmol/L for monovalent potassium ions."),
        "chloride":("chloride",1,"mEq/L equals mmol/L for monovalent chloride ions."),
        "creatinine":("creatinine",10000/113.1179,
                      "mg/dL to micromol/L; molar mass 113.1179 g/mol from "+NIST_CREATININE),
        "glucose":("glucose",10/180.1559,
                   "mg/dL to mmol/L; molar mass 180.1559 g/mol from "+NIST_GLUCOSE),
        "urea_nitrogen":("urea_nitrogen",1,"Blood urea nitrogen mg/dL retained; not urea mass."),
        "albumin":("albumin",10,"g/dL to g/L: 10 dL/L."),
    },
}
UNRESOLVED={
    "red_cells":"Source m/uL abbreviation must be explicitly verified as million per microlitre before mapping.",
    "rdw":"No exact modeled CBC analyte in current panel.",
    "bicarbonate":"Do not presume equivalence between source Bicarbonate and modeled Serum total CO2 method.",
    "anion_gap":"Different calculation definitions and correction context need review.",
}


def _numeric(x):
    return type(x) in (int,float) and 0<=x<=1e6 and math.isfinite(x)


def _require(condition,why):
    if not condition:raise ValueError(why)


def _validate_source(source,source_hash):
    _require(isinstance(source,dict) and source.get("schema")==SOURCE_SCHEMA and
             type(source_hash) is str and re.fullmatch(r"[a-f0-9]{64}",source_hash),"unsupported source or missing report digest")
    pinned=json.loads((ROOT/"tools/mimic_iv/manifest.json").read_text(encoding="utf-8"))
    identity=source.get("source")
    _require(isinstance(identity,dict) and identity.get("dataset")==pinned["dataset"]
             and identity.get("dataset_version")==pinned["version"] and identity.get("doi")==pinned["doi"]
             and identity.get("license")==pinned["license"],"source is not the pinned public demonstration dataset")
    records=source.get("source_files")
    _require(isinstance(records,list) and len(records)==len(REQUIRED_FILES),"source provenance incomplete")
    by_path={}
    for record in records:
        _require(isinstance(record,dict) and record.get("path") in REQUIRED_FILES and
                 record["path"] not in by_path and type(record.get("rows")) is int and record["rows"]>=0,
                 "invalid source-file provenance")
        by_path[record["path"]]=record.get("sha256")
    _require(by_path=={p:pinned["files"][p] for p in REQUIRED_FILES},"source archive checksum mismatch")
    cohort=source.get("cohort")
    counts=source.get("counts")
    _require(isinstance(cohort,dict) and type(cohort.get("panel")) is str and cohort["panel"] in PANELS
             and type(cohort.get("hours_after_admission")) is int and 1<=cohort["hours_after_admission"]<=168
             and isinstance(cohort.get("icd_prefixes"),list) and type(cohort.get("all_admissions")) is bool
             and cohort["all_admissions"]==(not cohort["icd_prefixes"]),"invalid source cohort")
    for code in cohort["icd_prefixes"]:
        _require(isinstance(code,dict) and set(code)=={"version","prefix"} and type(code["version"]) is int
                 and code["version"] in (9,10) and type(code["prefix"]) is str
                 and re.fullmatch(r"[A-Z0-9]{1,7}",code["prefix"]),"invalid coded source cohort")
    _require(isinstance(counts,dict) and all(type(counts.get(k)) is int and counts[k]>=0
             for k in ("selected_subjects","cohort_subjects","cohort_admissions")) and
             counts["selected_subjects"]<=counts["cohort_subjects"]<=counts["cohort_admissions"],
             "invalid source counts")
    kind=cohort["panel"];fields={**PANELS[kind]["required"],**PANELS[kind]["optional"]}
    measurements=source.get("measurements")
    _require(isinstance(measurements,dict) and set(measurements)==set(fields),"source analyte inventory mismatch")
    n=counts["selected_subjects"]
    for key,stat in measurements.items():
        _require(isinstance(stat,dict) and stat.get("unit")==fields[key][2]
                 and type(stat.get("n")) is int and type(stat.get("missing")) is int
                 and 0<=stat["n"]<=n and stat["n"]+stat["missing"]==n and stat["missing"]>=0
                 and stat.get("minimum_summary_subjects")==MIN_SUMMARY,"invalid source measurement count or unit")
        summary=stat.get("summary")
        if stat["n"]<MIN_SUMMARY:
            _require(summary is None,"small subject group may not be promoted")
        else:
            keys=("min","p25","median","p75","max")
            _require(isinstance(summary,dict) and set(summary)==set(keys)
                     and all(_numeric(summary[k]) for k in keys)
                     and [summary[k] for k in keys]==sorted(summary[k] for k in keys),"invalid source quartiles")
    return kind,fields,cohort,counts


def make_draft(audit,source,source_hash,*,version,time_ms):
    kind,fields,cohort,counts=_validate_source(source,source_hash)
    _require(type(version) is str and type(time_ms) is int and time_ms>=0,"explicit fictional version/time required")
    indexed=comparison._index(audit)
    chosen=[]
    for key,measurement in indexed.items():
        selection=dict(zip(comparison.SELECTION_FIELDS,key))
        selection["reference_components"]=list(selection["reference_components"])
        if selection["version"]==version and selection["time_ms"]==time_ms and selection["panel"]==kind:
            chosen.append((selection,measurement))
    _require(chosen,"explicit selected fictional version, time and panel not available")
    mappings=[]
    blocked={}
    conversions=[]
    targets=CBC_TARGETS if kind=="cbc" else CHEM_TARGETS
    codes=", ".join(f"ICD-{c['version']} {c['prefix']}" for c in cohort["icd_prefixes"]) or "all linked admissions"
    population=(f"Public MIMIC-IV demo, {codes}; selected {counts['selected_subjects']} distinct subjects from "
                f"{counts['cohort_subjects']} subjects/{counts['cohort_admissions']} coded or linked admissions. "
                "Hospital-selected, treatment and diagnosis timing not independently matched.")
    for key,spec in fields.items():
        stat=source["measurements"][key]
        if key not in CONVERSIONS[kind]:
            blocked[key]=UNRESOLVED.get(key,"No exact reviewed analyte conversion.")
            continue
        if stat["summary"] is None:
            blocked[key]="Suppressed: fewer than ten distinct subjects."
            continue
        target,factor,rationale=CONVERSIONS[kind][key]
        name,unit=targets[target]
        valid=[selection for selection,measurement in chosen if selection["name"]==name and selection["unit"]==unit
               and comparison._valid_summary(measurement)]
        if not valid:
            blocked[key]="No exact valid managed fictional aggregate in selected version/time/panel."
            continue
        raw=stat["summary"]
        converted={k:round(raw[k]*factor,6) for k in ("p25","median","p75")}
        _require(all(_numeric(x) for x in converted.values()),"converted source range exceeds aggregate contract")
        conversions.append({"source_key":key,"source_item":spec[0],"source_unit":spec[2],
                            "target_name":name,"target_unit":unit,"factor":factor,
                            "rationale":rationale,"candidate_groups":len(valid)})
        for selection in valid:
            context=(f"Earliest unambiguous linked same-specimen same-chart-time panel per subject within "
                     f"{cohort['hours_after_admission']} h of admission; source item {spec[0]} {spec[1]} ({spec[2]}). "
                     f"Explicit linear unit conversion factor {factor:.12g}: {rationale} "
                     f"Source aggregate SHA-256 {source_hash}. Fictional collection time {time_ms} ms "
                     "is not a clinically matched time or method; source cohort/assay/treatment context requires independent review.")
            reference={"title":"MIMIC-IV Clinical Database Demo v2.2 (candidate mapping)",
                       "citation":"https://doi.org/10.13026/dp1f-ex47","population":population,
                       "measurement_context":context,"unit":unit,"n":stat["n"],**converted}
            mapping_id="draft-"+canonical_sha256({"source_report":source_hash,"source_key":key,"selection":selection})[:24]
            mappings.append({"id":mapping_id,"selection":selection,"reference":reference,
                             "review":{"approved":False,"note":"Unreviewed candidate; a human must independently assess cohort, analyte, assay, timing, treatment and relevance before enabling a descriptive comparison."}})
    _require(mappings,"no exact candidate mappings available")
    return {"schema":comparison.SCHEMA,"mappings":mappings},{
        "schema":SCHEMA,"scope":"Unreviewed unit-explicit comparison candidates only; not clinical calibration",
        "source_report_sha256":source_hash,"fictional_audit_sha256":audit["aggregate_sha256"],
        "fictional_version":version,"fictional_time_ms":time_ms,"panel":kind,"eligible_mapping_count":len(mappings),
        "conversions":conversions,"blocked_source_fields":blocked,
        "limitations":["Report digest identifies supplied bytes; it does not certify report authenticity or clinical applicability.",
                       "The reference cohort is not matched to any fictional diagnosis or collection time; every candidate remains unapproved.",
                       "No individual patient records, model fitting, automatic review approval or runtime changes."]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit",required=True,type=Path)
    parser.add_argument("--paired",required=True,type=Path)
    parser.add_argument("--version",required=True)
    parser.add_argument("--time-ms",required=True,type=int)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--inventory",required=True,type=Path)
    args=parser.parse_args()
    if args.output.resolve()==args.inventory.resolve() or args.output.exists() or args.inventory.exists():
        parser.error("Choose distinct new output and inventory paths")
    data=args.paired.read_bytes()
    source=json.loads(data)
    fictional=json.loads(args.audit.read_text(encoding="utf-8"))
    manifest,inventory=make_draft(fictional,source,hashlib.sha256(data).hexdigest(),
                                  version=args.version,time_ms=args.time_ms)
    for path,body in ((args.output,manifest),(args.inventory,inventory)):
        with path.open("x",encoding="utf-8") as file:
            json.dump(body,file,indent=2,ensure_ascii=True,allow_nan=False)
            file.write("\n")
    print(f"{len(manifest['mappings'])} candidates; all review approvals false.")


if __name__=="__main__":
    main()
