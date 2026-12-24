"""Benchmark the real local backend using bounded disposable fictional encounters.

No application database, provider API, native physiology, or patient records.
This measures in-process backend latency, not network or clinical performance.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time
import uuid
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
import backend
from authority import SQLiteAuthority

SCHEMA="fictional-workspace-performance/1"
ROUTES=("new-judgment-thyroid","new-adrenal","new-renal","new-acid-base","new-judgment-nutrition")
QUESTIONS=("What brings you in today?","How long has this been going on?","Have you felt unusually tired?",
           "Have you noticed thirst?","Any bowel changes?","Have you had trouble concentrating?",
           "Have you had palpitations?","Have you felt unusually cold?")
NAMESPACE=uuid.UUID("498c4cfe-7170-4a56-a9d8-6ab5ebfdb27f")


def _budget(checkpoints,repeats,profile):
    if (not isinstance(checkpoints,(tuple,list)) or not checkpoints or
            any(type(n) is not int or not 1<=n<=100 for n in checkpoints) or
            list(checkpoints)!=sorted(set(checkpoints)) or type(repeats) is not int or not 1<=repeats<=20 or
            type(profile) is not str or profile not in {"short","long"}):
        raise ValueError("checkpoints must be increasing integers 1..100, repeats 1..20, profile short or long")


def _timing(values):
    return {"samples":len(values),"median_ms":round(statistics.median(values),2),
            "min_ms":round(min(values),2),"max_ms":round(max(values),2)}


def _require(condition,description):
    if not condition:raise RuntimeError("fictional benchmark invariant failed: "+description)


def _no_model(*args,**kwargs):
    raise RuntimeError("fictional benchmark must not invoke a model")


def benchmark(checkpoints=(5,10,20),repeats=5,profile="long"):
    """Use deterministic route/seed/command identity and a never-reused SQLite DB.

    Return aggregate timing and byte counts only. There are no observation
    values, dialogue text, identifiers, private reference or credentials.
    """
    _budget(checkpoints,repeats,profile)
    rows=[];commands=defaultdict(list);completed=0
    now=lambda:time.perf_counter()*1000
    with tempfile.TemporaryDirectory(prefix="fictional-workspace-performance-") as temp:
        db=Path(temp)/"fixture.sqlite3"
        with patch.object(backend,"DB",db),patch.dict(os.environ,{"GAME_PULSE_INSTALL":"","GAME_PME_DIR":""}),\
                patch.object(backend.LunaPipe,"complete",_no_model),patch.object(backend.LunaPipe,"complete_many",_no_model):
            boot=backend.handle({"op":"bootstrap","view":"workspace"})
            database=boot["database_id"]
            _require(not boot["sessions"],"empty initial session index")
            for index in range(1,checkpoints[-1]+1):
                request_id=uuid.UUID(int=(NAMESPACE.int&~0x7fffffff)|index)
                t=now();start=backend.handle({"op":"start","case_id":ROUTES[(index-1)%len(ROUTES)],
                                               "command_id":str(request_id),"database_id":database})
                commands["start"].append(now()-t)
                _require(start["status"]=="committed","start")
                pid=start["playthrough_id"];revision=start["projection"]["revision"];serial=0
                clinical=start["projection"]["data"]["clinical"]
                def command(kind,payload):
                    nonlocal revision,serial
                    serial+=1
                    t=now();reply=backend.handle({"op":"command","kind":kind,"payload":payload,
                        "playthrough_id":pid,"database_id":database,"expected_revision":revision,
                        "command_id":str(uuid.uuid5(NAMESPACE,f"{index}/{serial}/{kind}"))})
                    commands[kind].append(now()-t)
                    receipt=reply.get("receipt",{})
                    _require(receipt.get("status")=="committed",kind)
                    _require(receipt.get("revision")==revision+1,"monotonic revision")
                    revision=receipt["revision"]
                for question in QUESTIONS if profile=="long" else QUESTIONS[:1]:
                    command("ask_patient",{"question":question,"use_model":False})
                for exam in clinical["exams"] if profile=="long" else clinical["exams"][:1]:
                    command("clinical_examine",{"exam_id":exam["id"]})
                for panel in clinical["investigations"][:2 if profile=="long" else 1]:
                    command("order_clinical_investigation",{"test_id":panel["id"]})
                command("wait",{"duration_ms":7200000})
                if index%2==0:
                    snap=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":pid})["projection"]
                    c=snap["data"]["clinical"]
                    # No attempt to diagnose: fixed first public nondeferral label.
                    lead=next(x["id"] for x in c["diagnosis_catalog"] if x["id"]!="unresolved_assessment")
                    command("submit_diagnosis",{"leading_diagnosis":lead,"differential":[lead],
                        "evidence_ids":[e["id"] for e in c["evidence"]]})
                    completed+=1
                if index not in checkpoints:continue
                times=[];sizes=[];loads=[]
                original=SQLiteAuthority._load_state
                for _ in range(repeats):
                    counter=[0]
                    def counted(*args,**kwargs):
                        counter[0]+=1
                        return original(*args,**kwargs)
                    with patch.object(SQLiteAuthority,"_load_state",staticmethod(counted)):
                        t=now();view=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":pid});times.append(now()-t)
                    _require(view["database_id"]==database,"database identity")
                    _require(len(view["sessions"])==index,"session count")
                    _require(sum(s["status"]=="encounter_complete" for s in view["sessions"])==completed,"completed count")
                    _require(view["projection"]["revision"]==revision,"selected revision")
                    _require(counter[0]==1,"steady-state bootstrap must load one authority snapshot")
                    loads.append(counter[0]);sizes.append(len(json.dumps(view,separators=(",",":"),ensure_ascii=False).encode()))
                rows.append({"sessions":index,"completed":completed,"bootstrap":_timing(times),
                             "db_bytes":db.stat().st_size,"response_bytes":max(sizes),"load_calls":loads})
    return {"schema":SCHEMA,"scope":"Disposable fictional backend; deterministic route/seed; no model or native provider calls",
            "profile":profile,"repeats":repeats,"rows":rows,
            "command_timings":{kind:_timing(values) for kind,values in sorted(commands.items())},
            "limitations":["In-process local timings; no network, browser rendering, or native waveform generation.",
                           "Bounded synthetic history and authored cases; not clinical performance.",
                           "Timing varies with machine load; exact snapshot and session checks are invariant.",
                           "DB bytes describe the main SQLite file, not any transient sidecar files."]}


def write_report(path,result):
    with Path(path).open("x",encoding="utf-8") as file:
        json.dump(result,file,indent=2,ensure_ascii=True,allow_nan=False);file.write("\n")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoints",nargs="+",type=int,default=[5,10,20]);parser.add_argument("--repeats",type=int,default=5)
    parser.add_argument("--profile",choices=("short","long"),default="long");parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    if args.output.exists():parser.error("report already exists; choose a fresh path")
    try:result=benchmark(args.checkpoints,args.repeats,args.profile)
    except ValueError as exc:parser.error(str(exc))
    write_report(args.output,result)
    for row in result["rows"]:
        print(f"{row['sessions']} sessions: median {row['bootstrap']['median_ms']} ms, {row['response_bytes']} response bytes, {row['db_bytes']} DB bytes")

if __name__=="__main__":main()
