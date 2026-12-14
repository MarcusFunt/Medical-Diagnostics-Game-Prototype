"""Local developer-only inspector. Never imported by HTTP or model routes."""
import argparse,json,sqlite3,sys
from contextlib import closing
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"gate-a"))
from pulse_adapter import FIELDS, valid_checkpoint, PIN, BINDING_SHA, INITIAL_SHA
from authority import SQLiteAuthority,_sha256

def inspect(db,play_id):
    with closing(sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.execute("PRAGMA query_only=ON")
        c.execute("BEGIN")
        state=json.loads(c.execute("SELECT payload FROM authority_state WHERE singleton=1").fetchone()[0])
        play=state["plays"].get(play_id)
        if not play:return {"status":"not_found"}
        if "physiology" not in play:return {"status":"not_pulse_backed"}
        meta=play["physiology"]
        row=c.execute("SELECT snapshot FROM physiology_checkpoints WHERE playthrough_id=?",(play_id,)).fetchone()
        blob=row[0] if row else None
        basis=SQLiteAuthority._continuation_basis(play)
        cont=play.get("continuation",{})
        ok=valid_checkpoint(meta,blob,play) and all(cont.get(k)==v for k,v in basis.items()) and cont.get("integrity_sha256")==_sha256(basis)
        result={"schema":"developer-physiology-inspection/1","status":"committed_checkpoint_verified" if ok else "restore_blocked",
                "playthrough_id":play_id,"revision":play["revision"],"clinical_time_ms":play["elapsed_ms"],
                "engine_pin":PIN,"binding_sha256":BINDING_SHA,"initial_state_sha256":INITIAL_SHA,
                "limitation":"Engineering model outputs only; no live engine interrogation or clinical validation.",
                "observations":[]}
        if ok:
            result.update({"source_time_ms":meta["source_time_ms"],"remainder_ms":meta["remainder_ms"],
                           "snapshot_sha256":meta["state_sha256"],"snapshot_bytes":len(blob),
                           "adapter_version":meta["adapter_version"],"checkpoint_format":meta["format"],
                           "observations":[{"request":field,"raw_value":meta["values"][i],"raw_unit":unit,"display_unit":display}
                                           for i,(_,field,unit,display) in enumerate(FIELDS)]})
        return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",required=True);p.add_argument("--play",required=True)
    args=p.parse_args()
    try:result=inspect(args.db,args.play)
    except (sqlite3.Error,ValueError,KeyError,TypeError,OSError):result={"status":"inspection_unavailable"}
    print(json.dumps(result,indent=2,allow_nan=False))
    sys.exit(0 if result["status"]=="committed_checkpoint_verified" else 1)
