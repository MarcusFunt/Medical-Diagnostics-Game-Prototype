import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { assertWorkspaceProjection } from "./clinical-projection.mjs";
import { studyExport,studyMarkdown } from "./debrief-export.mjs";
import assert from "node:assert/strict";

const root=fileURLToPath(new URL("../../../",import.meta.url));
const python=process.env.GAME_TEST_PYTHON||process.env.PYTHON||"python";
const env={...process.env,PYTHONDONTWRITEBYTECODE:"1",PYTHONNOUSERSITE:"1"};
delete env.GAME_PULSE_INSTALL;delete env.GAME_PME_DIR;
const run=spawnSync(python,["-B","experiments/gate-a/clinical_projection_fixtures.py"],
                    {cwd:root,env,encoding:"utf8",maxBuffer:64*1024*1024});
if(run.error || run.status!==0) throw Error("Synthetic projection fixtures failed: "+(run.error?.message||run.stderr));
let count=0,exported=0;const completed=new Map();
for(const line of run.stdout.trim().split(/\r?\n/)){
  const {fixture,state}=JSON.parse(line);
  try {
    assertWorkspaceProjection(state);
    if(state.projection.status==="encounter_complete"){
      const report=studyExport(state.projection),markdown=studyMarkdown(report);
      assert.equal(report.encounter.revision,state.projection.revision);
      assert.equal(report.evidence.length,state.projection.data.clinical.evidence.length);
      assert.equal(report.trajectory_scope.horizon_ms,21600000);
      assert.equal(report.trajectory_scope.submission_at_or_beyond_horizon,false);
      assert.deepEqual(report.sample_changes,[]);
      const key=fixture.replace(/:(completed|restored)$/,"");const bytes=JSON.stringify(report);
      if(fixture.endsWith(":completed"))completed.set(key,{bytes,markdown});
      else{assert.deepEqual(completed.get(key),{bytes,markdown});completed.delete(key);}
      exported++;
    }else assert.throws(()=>studyExport(state.projection));
  }
  catch(e){throw Error(fixture+": "+e.message);}
  count++;
}
assert.equal(completed.size,0);assert.ok(exported>0);
console.log("Validated "+count+" generated synthetic public projections including "+exported+" completed/restored study exports.");
