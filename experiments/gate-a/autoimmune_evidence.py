"""Read only released antibody results and examination findings."""
import autoimmune_catalog as catalog
import autoimmune_pathology as immune

def evidence_roles(items,sex=None):
    roles=set()
    by_label={label:set(keys) for label,keys in catalog.PANELS.values()}
    for item in items:
        body=item.get("body")
        if not isinstance(body,dict):continue
        if item.get("kind")=="examination" and item.get("label")=="Focused immune examination":
            findings=body.get("findings",[])
            for organ,line in immune.SIGNS.items():
                if line in findings:roles.add("sign:"+organ)
        if item.get("kind")!="investigation" or type(item.get("source_ms")) is not int or item["source_ms"]<0:
            continue
        allowed=by_label.get(item.get("label"),set())
        seen=set()
        for result in body.get("qualitative",[]):
            if not isinstance(result,dict):continue
            key=result.get("code")
            if key not in allowed or key in seen:continue
            expected=(catalog.LABELS[key[4:]]+" (CSF)" if key.startswith("csf_") else catalog.LABELS[key])
            if result.get("name")!=expected:continue
            seen.add(key)
            if result.get("value")=="positive":roles.add("ab:"+key)
    return roles
