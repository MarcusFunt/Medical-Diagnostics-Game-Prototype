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
