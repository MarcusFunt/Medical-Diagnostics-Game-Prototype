"""Measure server-side bootstrap with a disposable fictional game database.

No live service, private patient or learner data, or model API calls.
The workload is small synthetic clinical encounters, not a browser/network
benchmark or a guarantee for very large artifact-heavy histories.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
from statistics import median
import tempfile
import time
from unittest.mock import patch
import uuid
import backend
from authority import SQLiteAuthority

def run(sizes=(10,30,60),repeats=5):
    sizes=tuple(sizes)
    if (not sizes or any(type(n) is not int or not 1<=n<=100 for n in sizes)
        or tuple(sorted(set(sizes)))!=sizes or type(repeats) is not int or not 1<=repeats<=20):
        raise ValueError("invalid bounded synthetic benchmark size")
    results=[]
    with tempfile.TemporaryDirectory(prefix="fictional-workspace-benchmark-") as temp:
        path=Path(temp)/"benchmark.sqlite3"
        with patch.object(backend,"DB",path),patch.dict(os.environ,{"GAME_PULSE_INSTALL":"","GAME_PME_DIR":""}):
            boot=backend.handle({"op":"bootstrap","view":"workspace"})
            db_id=boot["database_id"]
            cases=boot["catalog"]["data"]["clinical_cases"]
            if not cases:raise RuntimeError("no synthetic cases in disposable catalog")
            selected=None;created=0;completed=0
            for size in sizes:
                while created<size:
                    request={"op":"start","case_id":cases[created%len(cases)]["id"],
                             "command_id":str(uuid.uuid4()),"database_id":db_id}
                    started=backend.handle(request)
                    if started["status"]!="committed":raise RuntimeError("synthetic start failed")
                    selected=started["playthrough_id"]
                    if created%2==1:
                        revision=0
                        def command(kind,payload):
                            nonlocal revision
                            reply=backend.handle({"op":"command","kind":kind,"payload":payload,"playthrough_id":selected,
                                "database_id":db_id,"expected_revision":revision,"command_id":str(uuid.uuid4())})
                            if reply["receipt"]["status"]!="committed":raise RuntimeError("synthetic workload mutation failed")
                            revision=reply["receipt"]["revision"]
                            return reply
                        command("order_clinical_investigation",{"test_id":"cbc"})
                        command("wait",{"duration_ms":900000})
                        snapshot=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":selected})
                        clinical=snapshot["projection"]["data"]["clinical"]
                        label=clinical["diagnosis_catalog"][0]["id"]
                        command("submit_diagnosis",{"leading_diagnosis":label,"differential":[label],
                                                  "evidence_ids":[e["id"] for e in clinical["evidence"]]})
                        completed+=1
                    created+=1
                durations=[];calls=[];response_sizes=[]
                original=SQLiteAuthority._load_state
                for _ in range(repeats):
                    counter=0
                    def counted(*args,**kwargs):
                        nonlocal counter
                        counter+=1
                        return original(*args,**kwargs)
                    with patch.object(SQLiteAuthority,"_load_state",staticmethod(counted)):
                        t=time.perf_counter()
                        view=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":selected})
                        durations.append((time.perf_counter()-t)*1000)
                    calls.append(counter)
                    response_sizes.append(len(json.dumps(view,ensure_ascii=False,separators=(",",":")).encode("utf-8")))
                    sessions=view["sessions"]
                    if len(sessions)!=size or sum(s["status"]=="encounter_complete" for s in sessions)!=completed:
                        raise RuntimeError("workspace lost or duplicated a synthetic session")
                    summary=view.get("clinical_progress")
                    if summary is not None and (summary["overall"]["completed"]!=completed or
                                                summary["counts"]["active_clinical"]!=size-completed):
                        raise RuntimeError("learning progress aggregate disagrees with workspace")
                results.append({"sessions":size,"completed":completed,"repeats":repeats,
                    "median_ms":round(median(durations),2),"min_ms":round(min(durations),2),"max_ms":round(max(durations),2),
                    "max_authority_state_load_calls":max(calls),"response_bytes":max(response_sizes),
                    "database_file_bytes":path.stat().st_size,"learning_progress_present":summary is not None})
    return {"schema":"fictional-workspace-benchmark/1","scope":"Disposable synthetic backend only; no live data",
            "results":results,"limitations":["In-process response time, not browser or network latency.",
                    "Half completed with one CBC; not artifact-heavy or long-interview sessions.",
                    "Hardware and concurrent activity affect timings; do not treat as service-level guarantees."]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size",action="append",type=int,default=[])
    parser.add_argument("--repeats",type=int,default=5)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    result=run(args.size or (10,30,60),args.repeats)
    with args.output.open("x",encoding="utf-8") as file:json.dump(result,file,indent=2);file.write("\n")
if __name__=="__main__":main()
