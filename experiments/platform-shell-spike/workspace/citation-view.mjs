/** Filter only the public evidence fields already displayed by the workspace.
 * Selection is never modified, and original chronology/index stays stable. */
const strings=items=>Array.isArray(items)?items.filter(v=>typeof v==="string"):[];
const names=items=>Array.isArray(items)?items.map(v=>v?.name).filter(v=>typeof v==="string"):[];
export function citationRows(items,cited,filter,query){
  if(!Array.isArray(items)||!Array.isArray(cited)||typeof query!=="string"||
    !["all","cited","interview","examination","investigation"].includes(filter))return [];
  const q=query.trim().toLocaleLowerCase(),selected=new Set(cited);
  return items.map((item,index)=>({item,index})).filter(({item})=>{
    if(!item||typeof item.label!=="string"||typeof item.id!=="string"||
      !["interview","examination","investigation"].includes(item.kind))return false;
    if(filter==="cited"&&!selected.has(item.id)||filter!=="all"&&filter!=="cited"&&filter!==item.kind)return false;
    if(!q)return true;
    const b=item.body||{};
    const terms=[item.label,b.question,b.answer,...strings(b.findings),...strings(b.notes),
      ...names(b.measurements),...names(b.qualitative)].filter(v=>typeof v==="string");
    return terms.some(v=>v.toLocaleLowerCase().includes(q));
  });
}

// Mirror the authority and persistent-draft maximum; neither is relaxed.
export const MAX_CITATIONS=64;
export function updateCitations(cited,id,checked){
  if(checked)return cited.includes(id)||cited.length>=MAX_CITATIONS?cited:[...cited,id];
  return cited.includes(id)?cited.filter(value=>value!==id):cited;
}

// A card action can select only an exact observation in the current released
// projection. It is not a new order or evidence source, nor a grade signal.
export function updateReleasedCitation(draft, projection, targetId, id, checked){
 if(!projection || projection.status!=="active" || projection.target_id!==targetId ||
    projection.data?.continuation_status==="restore_blocked" ||
    !projection.data?.clinical?.evidence.some(item=>item.id===id))return draft;
 const cited=updateCitations(draft.cited,id,checked);
 return cited===draft.cited?draft:{...draft,cited};
}

// A tray is only a projection of the existing selected IDs. Preserve selection
// order and never guess a source for an unavailable or ambiguous identity.
export function pinnedCitationRows(items,cited){
  if(!Array.isArray(items)||!Array.isArray(cited))return [];
  const counts=new Map(),unique=new Map();
  for(const item of items)if(item&&typeof item.id==="string"&&item.id)
    counts.set(item.id,(counts.get(item.id)||0)+1);
  for(const item of items){
    if(!item||typeof item.id!=="string"||counts.get(item.id)!==1||typeof item.label!=="string"||
       !["interview","examination","investigation"].includes(item.kind)||!item.body||
       typeof item.body!=="object"||Array.isArray(item.body))continue;
    unique.set(item.id,item);
  }
  return [...new Set(cited)].flatMap(id=>unique.has(id)?[unique.get(id)]:[]);
}
