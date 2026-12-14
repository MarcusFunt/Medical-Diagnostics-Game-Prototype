"""Native regression for cardiovascular oxygen checkpoint persistence."""
import pathlib,sys,os,json,math,time,subprocess,csv,hashlib
S=pathlib.Path(__file__).resolve().parent
I=S/"build-cv-fix"/"install";B=I/"bin";O=S/"cv-fix-regression"
os.chdir(B);sys.path[:0]=[str(B),str(I/"python")];dll=os.add_dll_directory(str(B))
from pulse.engine.PulseEngine import PulseEngine,git_hash,version
from pulse.cdm.engine import SEDataRequestManager,SEDataRequest
from pulse.cdm.scalars import FrequencyUnit,PressureUnit
N=["HeartRate","SystolicArterialPressure","DiastolicArterialPressure","RespirationRate","MeanArterialOxygenPartialPressure","MeanArterialOxygenPartialPressureDelta","ChemoreceptorHeartRateScale","BaroreceptorHeartRateScale","MeanArterialCarbonDioxidePartialPressure"]
U=[FrequencyUnit.Per_min,PressureUnit.mmHg,PressureUnit.mmHg,FrequencyUnit.Per_min,PressureUnit.mmHg,PressureUnit.mmHg,None,None,PressureUnit.mmHg]
def mgr():return SEDataRequestManager([SEDataRequest.create_physiology_request(n,unit=u) for n,u in zip(N,U)])
def load(p,tag):
    e=PulseEngine();e.set_log_filename(str(O/(tag+".log")))
    assert e.serialize_from_file(str(p),mgr()),str(p)
    return e
def row(e):
    a=list(map(float,e.pull_data()));assert len(a)==10 and all(map(math.isfinite,a)),a;return a
def step(e):
    assert e.advance_time()
    return row(e)
def diff(a,b):return [abs(x-y) for x,y in zip(a,b)]
def equal(a,b):return all(math.isclose(x,y,rel_tol=0 if j==0 else 1e-8,abs_tol=1e-8 if j==0 else 1e-6) for j,(x,y) in enumerate(zip(a,b)))
def save(e,p):assert e.serialize_to_file(str(p))
def trace(e,n):return [row(e)]+[step(e) for _ in range(n)]
if len(sys.argv)>1 and sys.argv[1]=="child":
    e=load(pathlib.Path(sys.argv[2]),"fresh-process")
    pathlib.Path(sys.argv[3]).write_text(json.dumps(trace(e,150)))
    sys.exit(0)
O.mkdir(exist_ok=False)
report={"version":str(version()),"hash":str(git_hash()),"fields":["Time"]+N,"tolerance":{"abs":1e-6,"rel":1e-8,"time_abs_s":1e-8},"tests":{}}
def record(name,result):
    report["tests"][name]=result
    (O/"report.json").write_text(json.dumps(report,indent=2))
    print(name,result.get("status"),flush=True)
def run(name,fn):
    import traceback
    t=time.perf_counter()
    try:r=fn();r["wall_s"]=time.perf_counter()-t;record(name,r)
    except Exception:record(name,{"status":"FAIL","error":traceback.format_exc()})
initial=B/"states"/"StandardMale@0s.json"
def pin():
    expected=subprocess.check_output(["git","-C",str(S/"pulse-cv-fix"),"rev-parse","HEAD"],text=True).strip()
    assert expected=="a1b46e061e400209cc5782068709153c7d487fbf"
    assert str(git_hash())==expected[:7]
    assert initial.is_file()
    return {"status":"PASS","commit":expected,"state_sha256":hashlib.sha256(initial.read_bytes()).hexdigest()}
run("native_pin",pin)
def sweep():
    base=load(initial,"sweep-base")
    # Capture each 20 ms phase for 3.4 s, plus 4/5/10 s, and 3 s uninterrupted continuation.
    checkpoints=set(range(1,171))|{200,201,202,250,500}
    expected=[row(base)]
    for n in range(1,651):
        expected.append(step(base))
        if n in checkpoints:
            for ext in ["json","bin"]:
                save(base,O/f"phase-{n}.{ext}")
    cases=[];max_all=[0.]*10
    for n in sorted(checkpoints):
        for ext in ["json","bin"]:
            p=O/f"phase-{n}.{ext}";e=load(p,f"phase-{n}-{ext}")
            actual=trace(e,150);ref=expected[n:n+151]
            assert len(ref)==len(actual)
            maxerr=[max(abs(a[j]-b[j]) for a,b in zip(actual,ref)) for j in range(10)]
            max_all=[max(a,b) for a,b in zip(max_all,maxerr)]
            failures=[k for k,(a,b) in enumerate(zip(actual,ref)) if not equal(a,b)]
            cases.append({"checkpoint_step":n,"format":ext,"max_delta":maxerr,"first_failure_step":failures[0] if failures else None})
            # Keep snapshots at known failing phases and any failing new phase.
            if not failures and n not in {50,100,101,200,201,202,250,500}:p.unlink()
        (O/"sweep.json").write_text(json.dumps(cases,indent=2))
    failed=sum(c["first_failure_step"] is not None for c in cases)
    return {"status":"PASS" if not failed else "FAIL","passed":len(cases)-failed,"failed":failed,"max_delta":max_all}
def chain():
    a=load(initial,"chain-base");b=load(initial,"chain-restored");cases=[]
    for n in range(10):
        for k in range(100):step(a);step(b)
        p=O/f"chain-{n}.bin";save(b,p);b=load(p,f"chain-{n}")
        aa=trace(a,50);bb=trace(b,50)
        cases.append({"cycle":n,"pass":all(equal(x,y) for x,y in zip(aa,bb)),"max_delta":[max(abs(x[j]-y[j]) for x,y in zip(aa,bb)) for j in range(10)]})
    return {"status":"PASS" if all(x["pass"] for x in cases) else "FAIL","cycles":cases}
def restart():
    a=load(initial,"restart-base")
    for _ in range(100):step(a)
    p=O/"restart.bin";save(a,p);expected=trace(a,150)
    dest=O/"restart-child.json"
    r=subprocess.run([sys.executable,str(pathlib.Path(__file__).resolve()),"child",str(p),str(dest)],capture_output=True,text=True,timeout=60)
    assert r.returncode==0,r.stderr
    actual=json.loads(dest.read_text())
    return {"status":"PASS" if len(actual)==len(expected) and all(equal(x,y) for x,y in zip(actual,expected)) else "FAIL","max_delta":[max(abs(x[j]-y[j]) for x,y in zip(actual,expected)) for j in range(10)]}
def legacy():
    e=PulseEngine();e.set_log_filename(str(O/"legacy.log"))
    ok=e.serialize_from_file(str(S/"build-vs2022"/"install"/"bin"/"states"/"StandardMale@0s.json"),mgr())
    return {"status":"PASS" if not ok else "FAIL","legacy_accepted":bool(ok)}
def stripped():
    data=json.loads(initial.read_text())
    cv=data["Cardiovascular"]
    keys=[k for k in cv if k.lower() in {"lastcardiaccyclemeanarterialo2partialpressure_mmhg","cardiaccyclearterialo2partialpressure_mmhg"}]
    assert len(keys)==2, list(cv)
    results=[]
    for k in keys:
        d=json.loads(initial.read_text());del d["Cardiovascular"][k];p=O/(k+".json");p.write_text(json.dumps(d))
        e=PulseEngine();e.set_log_filename(str(O/(k+".log")));ok=e.serialize_from_file(str(p),mgr());results.append({"field":k,"accepted":bool(ok)})
    return {"status":"PASS" if not any(x["accepted"] for x in results) else "FAIL","cases":results}
def active_action():
    from pulse.cdm.patient_actions import SEExercise,SEAsthmaAttack
    cases=[]
    for name,action in [("exercise",SEExercise()),("asthma",SEAsthmaAttack())]:
        a=load(initial,name+"-baseline")
        if name=="exercise":action.get_intensity().set_value(0.06)
        else:action.get_severity().set_value(0.4)
        a.process_action(action)
        for _ in range(1500):step(a)
        p=O/(name+".json");save(a,p)
        content=p.read_text()
        assert ('"Exercise"' if name=="exercise" else '"AsthmaAttack"') in content,"Active action not found in snapshot"
        b=load(p,name+"-restored")
        aa=trace(a,300);bb=trace(b,300)
        cases.append({"action":name,"pass":all(equal(x,y) for x,y in zip(aa,bb)),"max_delta":[max(abs(x[j]-y[j]) for x,y in zip(aa,bb)) for j in range(10)]})
    return {"status":"PASS" if all(x["pass"] for x in cases) else "FAIL","cases":cases}
def legacy_string():
    from pulse.cdm.enums import eSerializationFormat
    e=PulseEngine();e.set_log_filename(str(O/"legacy-string.log"))
    old=S/"build-vs2022"/"install"/"bin"/"states"/"StandardMale@0s.json"
    ok=e.serialize_from_string(old.read_text(),mgr(),eSerializationFormat.JSON)
    return {"status":"PASS" if not ok else "FAIL","legacy_accepted":bool(ok)}

for name,fn in [("active_action",active_action),("legacy_string_rejection",legacy_string),("legacy_rejection",legacy),("missing_field_rejection",stripped),("fresh_process_restart",restart),("ten_checkpoint_chain",chain),("phase_sweep",sweep)]:
    if report["tests"]["native_pin"]["status"]=="PASS":run(name,fn)
report["status"]="PASS" if len(report["tests"])==8 and all(x["status"]=="PASS" for x in report["tests"].values()) else "FAIL"
(O/"report.json").write_text(json.dumps(report,indent=2));sys.exit(0 if report["status"]=="PASS" else 1)
