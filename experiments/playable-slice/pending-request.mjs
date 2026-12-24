// One tab's unresolved mutation. The stable storage key also reads v1 envelopes.
export const PENDING_KEY="medical-game.pending.v1";
const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const database=/^[0-9a-f]{32}$/;
const identifier=/^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$/;
const kinds=new Set(["order_tests","order_platform_investigation","order_pulse_laboratory","order_pulse_trace","open_platform_artifact","wait","ask_patient","open_artifact","request_interpretation","submit_diagnosis","review_case","skip_review","clinical_examine","order_clinical_investigation","cancel_clinical_investigation"]);
const conditions=new Set(["copd","pneumonia","ards","anemia","systolic-dysfunction","dehydration","fibrosis","renal-stenosis"]);
const object=v=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.getPrototypeOf(v)===Object.prototype;
const matches=(pattern,v)=>typeof v==="string"&&pattern.test(v);
const keys=(v,expected)=>object(v)&&Object.keys(v).length===expected.length&&expected.every(k=>Object.hasOwn(v,k));
export function parsePending(raw){
  if(typeof raw!=="string"||raw.length>32000)return null;
  try{
    const r=JSON.parse(raw);
    if(!keys(r,["version","databaseId","path","body"])||![1,2].includes(r.version)||!matches(database,r.databaseId)||!object(r.body))return null;
    const b=r.body;
    if(!matches(uuid,b.command_id))return null;
    const legacy=r.version===1;
    if(!legacy&&b.database_id!==r.databaseId)return null;
    const extra=legacy?[]:["database_id"];
    const config=Object.hasOwn(b,"provider_configuration");
    const condition=Object.hasOwn(b,"pulse_condition");
    if(r.path==="/api/start"&&(!config||(!legacy&&!condition&&["waveform-1","waveform-adapters-1","investigations-1","investigations-2","reference-data-1","ptb-xl-1"].includes(b.provider_configuration)))&&
       (!condition||(!legacy&&b.case_id==="Fixture-A"&&conditions.has(b.pulse_condition)))&&
       keys(b,["case_id","command_id",...extra,...(config?["provider_configuration"]:[]),...(condition?["pulse_condition"]:[])])&&matches(identifier,b.case_id)){
      return {...r,version:2,body:{...b,database_id:r.databaseId}};
    }
    if(r.path==="/api/action"&&keys(b,["playthrough_id","kind","expected_revision","payload","command_id",...extra])&&
       matches(identifier,b.playthrough_id)&&kinds.has(b.kind)&&Number.isSafeInteger(b.expected_revision)&&
       b.expected_revision>=0&&b.expected_revision<=2147483647&&object(b.payload)){
      return {...r,version:2,body:{...b,database_id:r.databaseId}};
    }
    return null;
  }catch{return null;}
}
// A blocked retry may follow a previously committed request. Keep its identity
// until a confirmed receipt or an explicit user discard.
export function isUncertainResponse(response){
  const statuses=[response?.status,response?.receipt?.status];
  return statuses.some(status=>["restore_blocked","storage_failed","internal_error","invalid_request"].includes(status));
}
export function encodePending(databaseId,path,body){
  const raw=JSON.stringify({version:2,databaseId,path,body:{...body,database_id:databaseId}});
  if(!parsePending(raw))throw Error("Invalid pending request");
  return raw;
}
