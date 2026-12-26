"""Emit synthetic Gate A public projection fixtures for JS contract smoke.

No real patient data, service DB, credentials or outside model calls.
Each isolated temporary SQLite database is discarded after the case.
"""
from dataclasses import asdict
import json
from pathlib import Path
import tempfile

from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import patient_state as patient


def cases():
    # A retired version authors no new case, so it has no fixture to project;
    # the version that replaced it covers the same patterns.
    for version in sorted(patient.SUPPORTED_MODELS-patient.RETIRED_MODELS):
        for seed in range(3):
            yield version,seed,{"model_version":version}
    for version in clinical.PRACTICE_VERSIONS:
        families=clinical.practice_families(version)
        for family in families:
            seed=next(s for s in range(300) if clinical.make_practice_case(s,version)["clinical_model"]["version"]==family)
            yield version,seed,{"practice_version":version}


def run(version,seed,generation):
    with tempfile.TemporaryDirectory(prefix="clinical-projection-fixture-") as temp:
        path=Path(temp)/"fixture.sqlite3"
        authority=SQLiteAuthority(path,player_safe=True)
        actor=Actor("synthetic-learner")
        serial=0
        def send(target,revision,kind,payload):
            nonlocal serial
            serial+=1
            r=authority.execute(actor,Command(f"fixture-{serial}",target,revision,kind,payload))
            if r.status!="committed":
                raise RuntimeError(f"Fixture {version} seed {seed}: {kind} {r.status}")
            return r
        gen=send("catalog",None,"generate_clinical_case",{"seed":seed,**generation})
        cid=gen.data["case_id"]
        send("case:"+cid,None,"start_playthrough",{"playthrough_id":"synthetic-play"})
        def emit(stage):
            p=authority.project(actor,"synthetic-play")
            if p.status not in ("active","encounter_complete"):
                raise RuntimeError(f"Fixture {version}: unexpected projection status {p.status}")
            state={"catalog":asdict(authority.project(actor,"catalog")),
                   "sessions":[{"playthrough_id":"synthetic-play","case_id":cid,
                                "elapsed_ms":p.elapsed_ms,"status":p.status}],
                   "projection":asdict(p)}
            print(json.dumps({"fixture":f"{version}:{seed}:{stage}","state":state},ensure_ascii=True),flush=True)
        def act(kind,payload):
            p=authority.project(actor,"synthetic-play")
            return send("synthetic-play",p.revision,kind,payload)
        emit("initial")
        act("ask_patient",{"question":"What brings you in today?"})
        act("clinical_examine",{"exam_id":"general"})
        if "practice_version" in generation:
            model=clinical.make_practice_case(seed,version)["clinical_model"]
        else:
            model=clinical.make_case(seed,version)["clinical_model"]
        for panel in clinical.investigations_for(model):
            act("order_clinical_investigation",{"test_id":panel})
        emit("ordered")
        act("wait",{"duration_ms":300000})
        emit("captured")
        act("wait",{"duration_ms":7200000})
        emit("released")
        p=authority.project(actor,"synthetic-play")
        lead=clinical.diagnoses(model)[0]
        act("submit_diagnosis",{"leading_diagnosis":lead,"differential":[lead],
                              "evidence_ids":[e["id"] for e in p.data["clinical"]["evidence"]]})
        emit("completed")
        authority=SQLiteAuthority(path,player_safe=True)
        emit("restored")


if __name__=="__main__":
    for version,seed,generation in cases():
        run(version,seed,generation)
