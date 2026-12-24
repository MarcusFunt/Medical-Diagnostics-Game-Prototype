"""Pure visible fictional adrenal-marker roles; no clinical diagnostic rules."""
from __future__ import annotations
import math
import water_balance_evidence as water

HORMONE_LABEL="Basal cortisol and ACTH"
PANELS={**water.PANELS,"basal_adrenal_markers":{"label":HORMONE_LABEL,"delay_ms":3600000}}
HORMONES={"Cortisol":"nmol/L","ACTH":"pg/mL"}
# Illustrative evidence gates only. Clinical basal cortisol interpretation is
# assay/time/context dependent; no stimulation response or proven etiology.
LOW_CORTISOL_MARKER=220
HIGH_ACTH_MARKER=60
LOW_ACTH_MARKER=25


def _pair(body):
    measurements=body.get("measurements")
    if not isinstance(measurements,list) or len(measurements)!=len(HORMONES):return None
    result={}
    for item in measurements:
        if not isinstance(item,dict):return None
        label=item.get("name");value=item.get("value")
        if (type(label) is not str or label not in HORMONES or label in result or item.get("unit")!=HORMONES[label]
                or type(value) not in (int,float) or not 0<=value<=100000 or not math.isfinite(value)):return None
        result[label]=value
    return result


def evidence_roles(items):
    roles=water.evidence_roles(items)
    for item in items:
        if item.get("kind")!="investigation" or item.get("label")!=HORMONE_LABEL:continue
        source=item.get("source_ms");body=item.get("body")
        if type(source) is not int or not 0<=source<=2**31-1 or not isinstance(body,dict):continue
        values=_pair(body)
        if values is None or values["Cortisol"]>=LOW_CORTISOL_MARKER:continue
        roles.add("low_basal_cortisol_marker")
        if values["ACTH"]>HIGH_ACTH_MARKER:roles.add("primary_like_hormone_pair")
        if values["ACTH"]<LOW_ACTH_MARKER:roles.add("central_like_hormone_pair")
    return roles
