// Group by version-pinned public route ID, never by private case truth.
const knownJudgment=new Set(["new-judgment-adrenal","new-judgment-thyroid","new-judgment-nutrition"]);
export function groupGenerationRoutes(routes,query="") {
 const q=query.trim().toLocaleLowerCase();
 const matches=r=>!q||[r.label,r.description,r.id].join(" ").toLocaleLowerCase().includes(q);
 const mixed=routes.filter(r=>r.group==="practice"&&!knownJudgment.has(r.id));
 return {mixed:mixed.filter(matches),recommended:mixed[0]?.id,
  judgment:routes.filter(r=>r.group==="practice"&&knownJudgment.has(r.id)&&matches(r)),
  focused:routes.filter(r=>r.group==="focused"&&matches(r))};
}

export const LIBRARY_BATCH=20;
/** Search complete public metadata before applying the UI window. */
export function indexCaseLibrary(state,query="",status="all") {
 const q=query.trim().toLocaleLowerCase();
 const matches=(...parts)=>!q||parts.join(" ").toLocaleLowerCase().includes(q);
 const byId=new Map((state.clinicalCases||[]).map(c=>[c.id,c]));
 const published=state.catalog.map(id=>({id,clinical:byId.get(id)}))
  .filter(({id,clinical})=>clinical&&matches(id,clinical.label,clinical.complaint));
 const sessions=state.sessions.map((session,index)=>({session,index,clinical:byId.get(session.case_id)}))
  .filter(({session,clinical})=>(status==="all"||session.status===status)&&
    matches(session.playthrough_id,session.case_id,session.status,clinical?.label||"",clinical?.complaint||""));
 return {published,sessions};
}
export function libraryWindow(rows,limit=LIBRARY_BATCH){
 const size=Number.isSafeInteger(limit)&&limit>0?limit:LIBRARY_BATCH;
 const shown=rows.slice(0,size);
 return {shown,remaining:rows.length-shown.length,total:rows.length};
}
