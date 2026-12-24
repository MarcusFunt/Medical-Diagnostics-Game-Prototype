import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { assertWorkspaceProjection } from "./clinical-projection.mjs";

const root=fileURLToPath(new URL("../../../",import.meta.url));
const python=process.env.GAME_TEST_PYTHON||process.env.PYTHON||"python";
const env={...process.env,PYTHONDONTWRITEBYTECODE:"1",PYTHONNOUSERSITE:"1"};
delete env.GAME_PULSE_INSTALL;delete env.GAME_PME_DIR;
const run=spawnSync(python,["-B","experiments/gate-a/clinical_projection_fixtures.py"],
                    {cwd:root,env,encoding:"utf8",maxBuffer:64*1024*1024});
if(run.error || run.status!==0) throw Error("Synthetic projection fixtures failed: "+(run.error?.message||run.stderr));
let count=0;
for(const line of run.stdout.trim().split(/\r?\n/)){
  const {fixture,state}=JSON.parse(line);
  try { assertWorkspaceProjection(state); }
  catch(e){throw Error(fixture+": "+e.message);}
  count++;
}
console.log("Validated "+count+" generated synthetic public projections.");
