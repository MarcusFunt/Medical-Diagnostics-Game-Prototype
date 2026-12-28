"""Evidence roles from released CSF findings, with specimen and unit checks."""
import math
import csf_cases as cases
import csf_physiology as csf

def roles(items):
    found=set()
    for item in items:
        body=item.get("body")
        if not isinstance(body,dict):continue
        if item.get("kind")=="examination" and item.get("label")=="Focused neurological examination":
            for key,line in cases.SIGNS.items():
                if line in body.get("findings",[]):found.add("sign:"+key)
        if item.get("kind")!="investigation" or type(item.get("source_ms")) is not int or item["source_ms"]<0:continue
        # The panel label is bound to the returned codes. Never infer from an
        # unlabelled number or a different specimen.
        import csf_clinical as clinical
        panel=clinical.LABEL_TO_PANEL.get(item.get("label"))
        if panel is None:continue
        allowed={k[4:]:unit for k,_,unit,_ in clinical.MEASURES[panel]}
        qual={k[4:] for k,_ in clinical.QUALITATIVE_PANELS.get(panel,())}
        nums={}
        for m in body.get("measurements",[]):
            if not isinstance(m,dict):continue
            k=m.get("code");v=m.get("value")
            if k in nums or k not in allowed or m.get("unit")!=allowed[k] or m.get("name")!=clinical.NUM[k][0] or type(v) not in (int,float) or not math.isfinite(v) or v<0:
                continue
            nums[k]=v
        for q in body.get("qualitative",[]):
            if (isinstance(q,dict) and q.get("code") in qual
                    and q.get("name")==clinical.TEST_LABELS[q["code"]]
                    and q.get("value") in clinical.CAT[q["code"]]):
                found.add("qual:"+q["code"]+":"+str(q["value"]))
        if "wbc" in nums:
            w=nums["wbc"]
            if w<=5:found.add("low_wbc")
            if w>10:found.add("pleocytosis")
            if w>100:found.add("marked_pleocytosis")
            if w>10 and "neut" in nums and nums["neut"]/w>.6:found.add("neutrophilic")
            if w>10 and "lymph" in nums and nums["lymph"]/w>.6:found.add("lymphocytic")
        if nums.get("protein",0)>55:found.add("high_protein")
        if "glucose_ratio" in nums and nums["glucose_ratio"]<.4:found.add("low_glucose_ratio")
        if nums.get("opening_pressure",0)>25:found.add("high_pressure")
        if nums.get("rbc_final",0)>3000:found.add("blood_final")
        if nums.get("rbc_first",0)>3000 and nums.get("rbc_final",float("inf"))<.5*nums["rbc_first"]:found.add("sample_clearing")
        if nums.get("igg_index",0)>.7:found.add("high_igg_index")
    return found

def evidence_roles(items,sex=None):
    return roles(items)
