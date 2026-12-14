// One tab's unresolved mutation. No credentials. No automatic replay.
export const PENDING_KEY="medical-game.pending.v1";
const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export function parsePending(raw){
  if(typeof raw!=="string"||raw.length>32000)return null;
  try{
    const r=JSON.parse(raw), b=r?.body;
    if(r?.version!==1||!(/^[0-9a-f]{32}$/).test(r.databaseId)||!b||!uuid.test(b.command_id))return null;
    if(r.path==="/api/start"&&typeof b.case_id==="string")return r;
    if(r.path==="/api/action"&&typeof b.playthrough_id==="string"&&typeof b.kind==="string"&&
       Number.isSafeInteger(b.expected_revision)&&b.expected_revision>=0&&b.payload&&
       typeof b.payload==="object"&&!Array.isArray(b.payload))return r;
    return null;
  }catch{return null;}
}
export function encodePending(databaseId,path,body){
  const raw=JSON.stringify({version:1,databaseId,path,body});
  if(!parsePending(raw))throw Error("Invalid pending request");
  return raw;
}
