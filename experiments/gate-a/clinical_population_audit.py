"""Developer-only synthetic population audit; never reads any patient database.

Run from repository root with the pinned Python. The output is an aggregate
of authored model observations and managed fixture acquisitions, not clinical
validation or an empirical population prevalence estimate.
"""
from __future__ import annotations

import argparse
from collections import Counter,defaultdict
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2] if Path(__file__).parent.name=="gate-a" else Path.cwd()
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"experiments/gate-a"))
from contracts.platform_v1 import canonical_sha256
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient

SCHEMA="fictional-population-audit/1"


def quantiles(values):
    if not values:
        raise ValueError("empty audit statistic")
    ordered=sorted(values)
    def q(fraction):
        at=(len(ordered)-1)*fraction
        i=int(at);weight=at-i
        return round(ordered[i]*(1-weight)+ordered[min(i+1,len(ordered)-1)]*weight,6)
    mean=math.fsum(ordered)/len(ordered)
    sd=math.sqrt(math.fsum((v-mean)**2 for v in ordered)/(len(ordered)-1)) if len(ordered)>1 else None
    return {"n":len(ordered),"min":ordered[0],"p05":q(.05),"p25":q(.25),"median":q(.5),
            "p75":q(.75),"p95":q(.95),"max":ordered[-1],"mean":round(mean,6),
            "sample_sd":round(sd,6) if sd is not None else None}


def _number(value):
    return type(value) in (int,float) and -1e6<=value<=1e6 and math.isfinite(value)


class _Group:
    def __init__(self):
        self.cases=0
        self.snapshots=0
        self.numeric=defaultdict(list)
        self.qualitative=Counter()
        self.availability=Counter()
    def observe(self,key,value):
        if not _number(value):
            raise ValueError(f"invalid numeric observation for {key}")
        self.numeric[key].append(value)
    def summarize(self,model,reference):
        return {"model_version":model,"reference_components":list(reference),"cases":self.cases,"snapshots":self.snapshots,
                "measurements":[{"source":source,"panel":panel,"method":method,"time_ms":time,"name":name,
                                  "unit":unit,**quantiles(values)}
                                for (source,panel,method,time,name,unit),values in sorted(self.numeric.items())],
                "constant_measurements":[{"source":source,"panel":panel,"method":method,"time_ms":time,
                                          "name":name,"unit":unit,"n":len(values),"value":values[0]}
                                         for (source,panel,method,time,name,unit),values in sorted(self.numeric.items())
                                         if len(values)>=3 and min(values)==max(values)],
                "qualitative":[{"panel":panel,"time_ms":time,"name":name,"value":value,"n":n}
                               for (panel,time,name,value),n in sorted(self.qualitative.items())],
                "availability":[{"panel":panel,"time_ms":time,"kind":kind,"n":n}
                                for (panel,time,kind),n in sorted(self.availability.items())]}


def _record_panel(group,panel,body,source,method,time):
    context=body.get("collection_context")
    if context is not None:
        if (not isinstance(context,dict) or context.get("kind")!="historical_chart"
                or "days_before_encounter" not in context):
            raise ValueError("invalid historical collection context")
        days=context["days_before_encounter"]
        if (days is not None and (type(days) is not int or days<=0)
                or days is None and body.get("measurements")
                or days is not None and not body.get("measurements")):
            raise ValueError("invalid historical collection evidence")
        # Historical values must not be pooled as current measurements, and
        # repeated chart retrieval is not a new blood sample.
        group.availability[panel,time,"historical_available" if context.get("days_before_encounter") else "historical_missing"]+=1
        return
    measurements=body.get("measurements",[])
    if not isinstance(measurements,list):
        raise ValueError("malformed numeric panel")
    seen=set()
    for entry in measurements:
        name,unit=entry.get("name"),entry.get("unit")
        if type(name) is not str or not name or type(unit) is not str or not unit or name in seen:
            raise ValueError("invalid numeric measurement identity")
        seen.add(name)
        group.observe((source,panel,method,time,name,unit),entry.get("value"))
    qualitative=body.get("qualitative",[])
    if not isinstance(qualitative,list):
        raise ValueError("malformed qualitative panel")
    qualitative_names=set()
    for entry in qualitative:
        name,value=entry.get("name"),entry.get("value")
        if type(name) is not str or not name or type(value) is not str or not value or name in qualitative_names:
            raise ValueError("invalid qualitative result")
        qualitative_names.add(name)
        group.qualitative[panel,time,name,value]+=1
    kind=("numeric_and_qualitative" if measurements and qualitative else "numeric" if measurements
          else "qualitative" if qualitative else "written_or_artifact_context")
    group.availability[panel,time,kind]+=1


def _overlap(groups):
    # Descriptive range-overlap only, not a diagnostic classifier performance.
    records=[]
    keys=sorted(groups)
    for left_index,left in enumerate(keys):
        for right in keys[left_index+1:]:
            if left[0]!=right[0]:
                continue  # never pool distinct model-version populations
            a,b=groups[left],groups[right]
            for key in sorted(a.numeric.keys()&b.numeric.keys()):
                if key[0]!="managed_acquisition":
                    continue
                x,y=a.numeric[key],b.numeric[key]
                lo=max(min(x),min(y));hi=min(max(x),max(y))
                if len(x)<3 or len(y)<3:
                    continue
                fraction_x=sum(min(y)<=v<=max(y) for v in x)/len(x)
                fraction_y=sum(min(x)<=v<=max(x) for v in y)/len(y)
                records.append({"model_version":left[0],"left_components":list(left[1]),"right_components":list(right[1]),
                    "panel":key[1],"method":key[2],"time_ms":key[3],"name":key[4],"unit":key[5],
                    "left_n":len(x),"right_n":len(y),"common_range":[lo,hi] if lo<=hi else None,
                    "left_fraction_in_right_range":round(fraction_x,6),"right_fraction_in_left_range":round(fraction_y,6)})
    return records


def audit(versions,seed_start=0,seed_count=30,times_ms=(0,7200000,21600000)):
    versions=tuple(versions);times_ms=tuple(times_ms)
    allowed=patient.SUPPORTED_MODELS|set(clinical.PRACTICE_VERSIONS)
    if (not versions or len(set(versions))!=len(versions)
            or any(type(v) is not str or v not in allowed for v in versions)
            or type(seed_start) is not int or type(seed_count) is not int
            or not 0<=seed_start<=2**31-1 or not 1<=seed_count<=5000
            or seed_start+seed_count-1>2**31-1
            or not times_ms or len(times_ms)>25
            or any(type(t) is not int or not 0<=t<=patient.MAX_TIME_MS for t in times_ms)
            or tuple(sorted(set(times_ms)))!=times_ms):
        raise ValueError("invalid synthetic audit scope")
    summaries=[]
    for version in versions:
        groups=defaultdict(_Group)
        panel_counts=Counter()
        for seed in range(seed_start,seed_start+seed_count):
            case=clinical.make_practice_case(seed,version) if version in clinical.PRACTICE_VERSIONS else clinical.make_case(seed,version,replay=True)
            model=case["clinical_model"]
            g=groups[(model["version"],tuple(sorted(clinical.diagnoses(model))))]
            g.cases+=1
            for time in times_ms:
                snapshot=patient.snapshot(model,"developer-synthetic-audit",case["case_version_id"],time,0)
                g.snapshots+=1
                vitals=clinical.vitals(clinical.state_at(model,time,snapshot))
                for name,unit in (("temperature_c","Cel"),("respiratory_rate","1/min"),("spo2_percent","%"),
                                  ("heart_rate","1/min")):
                    g.observe(("vital","clinical vitals","authored snapshot",time,name,unit),vitals[name])
                if isinstance(vitals.get("blood_pressure"),str):
                    parts=vitals["blood_pressure"].split("/")
                    if len(parts)!=2:
                        raise ValueError("invalid fictional pressure")
                    for name,v in zip(("Systolic pressure","Diastolic pressure"),parts):
                        g.observe(("vital","clinical vitals","authored snapshot",time,name,"mmHg"),float(v))
                for panel in clinical.investigations_for(model):
                    if lab.managed(panel,model["version"]):
                        protocol=lab.measurement_protocol(case,panel)
                        acquisition=lab.capture(snapshot,"audit-"+panel+"-"+str(time),panel,protocol=protocol)
                        identity=acquisition["acquisition"];body=acquisition["body"]
                        if (identity["source_ms"]!=time or identity["patient_snapshot_sha256"]!=snapshot["sha256"]
                                or identity["body_sha256"]!=canonical_sha256(body)):
                            raise ValueError("invalid synthetic acquisition binding")
                        source,method="managed_acquisition",identity["method"]
                    else:
                        body,_=clinical.report(model,time,panel,snapshot)
                        source,method="written_or_artifact_context","authored preview, no waveform artifact validation"
                    _record_panel(g,panel,body,source,method,time)
                    panel_counts[panel,source]+=1
        summaries.append({"version":version,"cases":seed_count,"groups":[g.summarize(*key) for key,g in sorted(groups.items())],
                          "panel_capture_counts":[{"panel":name,"source":source,"n":n} for (name,source),n in sorted(panel_counts.items())],
                          "descriptive_range_overlap":_overlap(groups)})
    result={"schema":SCHEMA,"scope":"Developer-only authored synthetic observations; no real patient records or clinical validation",
            "seed_start":seed_start,"seed_count":seed_count,"times_ms":list(times_ms),"versions":summaries,
            "limitations":["Range overlap depends on the authored distribution and sample size, not actual diagnostic accuracy.",
                           "Historical chart presence is counted separately per audit time; not treated as a new specimen.",
                           "Constant measurements are review hints, not automatically defects; some authored context is intentionally fixed.",
                           "Written/ECG artifact context is not validation of physical measurements or native waveforms."]}
    return {**result,"aggregate_sha256":canonical_sha256(result)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="append",default=[])
    parser.add_argument("--seed-start",type=int,default=0)
    parser.add_argument("--seed-count",type=int,default=30)
    parser.add_argument("--time-ms",action="append",type=int,default=[])
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    versions=args.version or sorted(patient.SUPPORTED_MODELS)
    report=audit(versions,args.seed_start,args.seed_count,args.time_ms or (0,7200000,21600000))
    text=json.dumps(report,indent=2,ensure_ascii=True,allow_nan=False)+"\n"
    if args.output:
        # No overwrite: preserve earlier independent runs.
        with args.output.open("x",encoding="utf-8") as file:
            file.write(text)
    else:
        sys.stdout.write(text)


if __name__=="__main__":
    main()
