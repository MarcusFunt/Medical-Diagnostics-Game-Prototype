"""Developer-only paired authored trajectories; distinguish ideal and observed change."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2] if Path(__file__).parent.name=="gate-a" else Path.cwd()
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/"experiments/gate-a"))
from contracts.platform_v1 import canonical_sha256
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
from clinical_population_audit import _number,quantiles

SCHEMA="fictional-trajectory-audit/1"


def _measurements(body):
    items=body.get("measurements",[])
    if not isinstance(items,list):raise ValueError("invalid numeric panel")
    result={}
    for item in items:
        if not isinstance(item,dict) or not isinstance(item.get("name"),str) or not item["name"] or not isinstance(item.get("unit"),str) or not item["unit"] or not _number(item.get("value")):
            raise ValueError("invalid numeric measurement")
        key=(item["name"],item["unit"])
        if key in result:raise ValueError("duplicate numeric measurement")
        result[key]=item["value"]
    return result


def _draw(snapshot,case,panel):
    protocol=lab.measurement_protocol(case,panel)
    order="trajectory-"+panel+"-"+str(snapshot["clinical_time_ms"])
    captured=lab.capture(snapshot,order,panel,protocol=protocol)
    identity=captured["acquisition"];body=captured["body"]
    if (identity["source_ms"]!=snapshot["clinical_time_ms"] or identity["patient_snapshot_sha256"]!=snapshot["sha256"]
            or identity["case_version_id"]!=snapshot["case_version_id"] or identity["order_id"]!=order
            or identity["body_sha256"]!=canonical_sha256(body)
            or identity["sha256"]!=canonical_sha256({k:v for k,v in identity.items() if k!="sha256"})):
        raise ValueError("invalid synthetic acquisition binding")
    ideal=lab.measure(snapshot["values"],snapshot["profile"]["sex"],panel=panel,model_version=snapshot["model_version"])
    before,observed=_measurements(ideal),_measurements(body)
    if before.keys()!=observed.keys():raise ValueError("ideal and observed measurement identities differ")
    return identity["method"],protocol,before,observed


def _values(snapshot):
    return {key:(row.get("status"),row.get("unit"),row.get("value")) for key,row in snapshot["values"].items()}


def _summarize(key,triples):
    ideal=[a for a,_,_ in triples];observed=[b for _,b,_ in triples];component=[c for _,_,c in triples]
    return {"panel":key[0],"method":key[1],"name":key[2],"unit":key[3],"n":len(triples),
            "ideal_delta":quantiles(ideal),"observed_delta":quantiles(observed),
            "measurement_component":quantiles(component),
            "ideal_unchanged":sum(a==0 for a in ideal),"observed_unchanged":sum(b==0 for b in observed),
            "observed_changed_when_ideal_unchanged":sum(a==0 and b!=0 for a,b,_ in triples),
            "ideal_changed_observed_unchanged":sum(a!=0 and b==0 for a,b,_ in triples),
            "measurement_component_nonzero":sum(c!=0 for c in component)}


def audit(versions,*,seed_start=0,seed_count=30,baseline_ms=0,followup_ms=21600000):
    versions=tuple(versions)
    allowed=patient.SUPPORTED_MODELS|set(clinical.PRACTICE_VERSIONS)
    if (not versions or len(set(versions))!=len(versions)
            or any(type(v) is not str or v not in allowed for v in versions)
            or any(type(x) is not int for x in (seed_start,seed_count,baseline_ms,followup_ms))
            or not 0<=seed_start<=2**31-1 or not 1<=seed_count<=5000
            or seed_start+seed_count-1>2**31-1 or not 0<=baseline_ms<followup_ms<=patient.MAX_TIME_MS):
        raise ValueError("invalid fictional trajectory scope")
    summaries=[]
    for version in versions:
        groups=defaultdict(lambda:{"cases":0,"state_unchanged":0,"measurements":defaultdict(list),"nonnumeric":Counter()})
        for seed in range(seed_start,seed_start+seed_count):
            case=clinical.make_practice_case(seed,version) if version in clinical.PRACTICE_VERSIONS else clinical.make_case(seed,version,replay=True)
            model=case["clinical_model"]
            g=groups[(model["version"],tuple(sorted(clinical.diagnoses(model))))]
            g["cases"]+=1
            first=patient.snapshot(model,"developer-trajectory",case["case_version_id"],baseline_ms,0)
            last=patient.snapshot(model,"developer-trajectory",case["case_version_id"],followup_ms,0)
            g["state_unchanged"]+=_values(first)==_values(last)
            for panel in clinical.investigations_for(model):
                if not lab.managed(panel,model["version"]):continue
                m0,protocol0,ideal0,observed0=_draw(first,case,panel)
                m1,protocol1,ideal1,observed1=_draw(last,case,panel)
                if (m0,protocol0)!=(m1,protocol1) or ideal0.keys()!=ideal1.keys() or observed0.keys()!=observed1.keys():
                    raise ValueError("incompatible measurement identity between timepoints")
                if not ideal0:g["nonnumeric"][panel]+=1
                for name,unit in ideal0:
                    key=name,unit
                    a=round(ideal1[key]-ideal0[key],6)
                    b=round(observed1[key]-observed0[key],6)
                    c=round(b-a,6)
                    if protocol0 is None and c!=0:raise ValueError("unvaried acquisition diverged from ideal measurement")
                    g["measurements"][panel,m0,name,unit].append((a,b,c))
        summaries.append({"version":version,"cases":seed_count,"groups":[
            {"model_version":model,"reference_components":list(reference),"cases":g["cases"],
             "state_unchanged_cases":g["state_unchanged"],
             "measurements":[_summarize(key,triples) for key,triples in sorted(g["measurements"].items())],
             "nonnumeric_managed_panels":[{"panel":p,"cases":n} for p,n in sorted(g["nonnumeric"].items())]}
            for (model,reference),g in sorted(groups.items())]})
    body={"schema":SCHEMA,"scope":"Developer-only paired authored fictional acquisitions; no clinical validation",
          "seed_start":seed_start,"seed_count":seed_count,"baseline_ms":baseline_ms,"followup_ms":followup_ms,
          "versions":summaries,"limitations":[
              "Ideal is the authored numerical measurement before fictional measurement variation, not actual in-vivo truth.",
              "The observed delta uses two exact simulated collection identities; measurement component is observed delta minus ideal delta, including rounding.",
              "Static or changing state counts describe the simulation only; some pathways intentionally freeze or are idealized.",
              "No patient records, clinical estimates, interventions, clinical calibration, or model fitting. No after-six-hour clinical prediction is claimed."]}
    return {**body,"aggregate_sha256":canonical_sha256(body)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="append",default=[])
    parser.add_argument("--seed-start",type=int,default=0)
    parser.add_argument("--seed-count",type=int,default=30)
    parser.add_argument("--baseline-ms",type=int,default=0)
    parser.add_argument("--followup-ms",type=int,default=21600000)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    result=audit(args.version or sorted(patient.SUPPORTED_MODELS),seed_start=args.seed_start,seed_count=args.seed_count,
                 baseline_ms=args.baseline_ms,followup_ms=args.followup_ms)
    with args.output.open("x",encoding="utf-8") as file:
        json.dump(result,file,ensure_ascii=True,allow_nan=False,indent=2);file.write("\n")


if __name__=="__main__":
    main()
