"""Compare authored simulation summaries to explicitly mapped aggregates.

Developer-only, no patient records, no model fitting, no clinical validation.
The caller supplies manually checked aggregate statistics with source context.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2] if Path(__file__).parent.name=="gate-a" else Path.cwd()
sys.path.insert(0,str(ROOT))
from contracts.platform_v1 import canonical_sha256

SCHEMA="reference-aggregate-comparison/1"
AUDIT_SCHEMA="fictional-population-audit/1"
SELECTION_FIELDS=("version","model_version","reference_components","source","panel","method","time_ms","name","unit")
MEASUREMENT_FIELDS=("source","panel","method","time_ms","name","unit")
REFERENCE_FIELDS={"title","citation","population","measurement_context","unit","n","p25","median","p75"}

def _text(x):
    return type(x) is str and 0<len(x.strip())<=2000

def _numeric(x):
    return type(x) in (int,float) and -1e6<=x<=1e6 and math.isfinite(x)

def _valid_summary(row):
    return (type(row.get("n")) is int and row["n"]>=3
            and all(_numeric(row.get(x)) for x in ("p25","median","p75"))
            and row["p25"]<=row["median"]<=row["p75"])

def _key(selection):
    if (not isinstance(selection,dict) or set(selection)!=set(SELECTION_FIELDS)
        or any(not _text(selection[x]) for x in SELECTION_FIELDS if x not in ("reference_components","time_ms"))
        or selection["source"]!="managed_acquisition"
        or type(selection["time_ms"]) is not int or selection["time_ms"]<0
        or not isinstance(selection["reference_components"],list) or not selection["reference_components"]
        or any(not _text(x) for x in selection["reference_components"])
        or sorted(set(selection["reference_components"]))!=selection["reference_components"]):
        raise ValueError("invalid exact simulation selection")
    return tuple(tuple(selection[x]) if x=="reference_components" else selection[x] for x in SELECTION_FIELDS)

def _index(audit):
    if not isinstance(audit,dict) or audit.get("schema")!=AUDIT_SCHEMA:
        raise ValueError("unsupported audit schema")
    body={k:v for k,v in audit.items() if k!="aggregate_sha256"}
    if audit.get("aggregate_sha256")!=canonical_sha256(body):
        raise ValueError("audit aggregate checksum mismatch")
    indexed={}
    for version in audit["versions"]:
        for group in version["groups"]:
            for measurement in group["measurements"]:
                if measurement["source"]!="managed_acquisition":
                    continue
                selection={"version":version["version"],"model_version":group["model_version"],
                    "reference_components":group["reference_components"],**{k:measurement[k] for k in MEASUREMENT_FIELDS}}
                key=_key(selection)
                if key in indexed:
                    raise ValueError("duplicate simulation aggregate identity")
                indexed[key]=measurement
    return indexed

def compare(audit,manifest):
    index=_index(audit)
    if (not isinstance(manifest,dict) or set(manifest)!={"schema","mappings"}
        or manifest["schema"]!=SCHEMA or not isinstance(manifest["mappings"],list)
        or not 1<=len(manifest["mappings"])<=10000):
        raise ValueError("invalid reference mapping manifest")
    ids=set();rows=[]
    for mapping in manifest["mappings"]:
        if (not isinstance(mapping,dict) or set(mapping)!={"id","selection","reference","review"}
            or not _text(mapping["id"]) or mapping["id"] in ids):
            raise ValueError("invalid or duplicate reference mapping identity")
        ids.add(mapping["id"])
        row={"id":mapping["id"],"status":"not_comparable"}
        def reject(reason):
            rows.append({**row,"reason":reason})
        try:
            key=_key(mapping["selection"])
        except ValueError:
            reject("invalid_exact_selection");continue
        row["selection"]=mapping["selection"]
        sim=index.get(key)
        if sim is None:
            reject("exact_simulation_group_not_available");continue
        ref=mapping["reference"];review=mapping["review"]
        if (not isinstance(ref,dict) or set(ref)!=REFERENCE_FIELDS
            or any(not _text(ref.get(x)) for x in ("title","citation","population","measurement_context","unit"))
            or not _valid_summary(ref)):
            reject("invalid_reference_aggregate_or_context");continue
        if ref["unit"]!=mapping["selection"]["unit"]:
            reject("unit_mismatch_no_implicit_conversion");continue
        if (not isinstance(review,dict) or set(review)!={"approved","note"}
            or review["approved"] is not True or not _text(review["note"])):
            reject("explicit_mapping_review_required");continue
        if not _valid_summary(sim):
            reject("insufficient_or_invalid_simulated_aggregate");continue
        lo=max(sim["p25"],ref["p25"]);hi=min(sim["p75"],ref["p75"])
        rows.append({**row,"status":"descriptive_comparison",
            "simulation":{k:sim[k] for k in ("n","p25","median","p75")},
            "reference":ref,"mapping_review":review["note"],
            "median_difference":round(sim["median"]-ref["median"],6),
            "iqr_intersection":[lo,hi] if lo<=hi else None})
    return {"schema":SCHEMA,"scope":"Descriptive authored simulation versus manually mapped aggregates; not calibration or clinical validation",
        "source_audit_sha256":audit["aggregate_sha256"],"comparisons":rows,
        "limitations":["Review approval is caller-provided, not independently verified.",
                       "No case-level matching, inference, diagnostic threshold evaluation, or fitting.",
                       "No implicit unit conversion or substitution of a different version, group, sampling time, or method."]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit",required=True,type=Path)
    parser.add_argument("--mapping",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    with args.audit.open(encoding="utf-8") as file:audit=json.load(file)
    with args.mapping.open(encoding="utf-8") as file:manifest=json.load(file)
    result=compare(audit,manifest)
    with args.output.open("x",encoding="utf-8") as file:json.dump(result,file,ensure_ascii=True,indent=2,allow_nan=False);file.write("\n")
if __name__=="__main__":main()
