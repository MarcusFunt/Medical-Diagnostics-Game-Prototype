"""Pure visible fictional electrolyte evidence and source-time pairing."""
from __future__ import annotations
import math

SERUM_LABEL="Sodium and osmolality panel"
URINE_LABEL="Spot urine sodium and osmolality"
PANELS={"sodium_osmolality":{"label":SERUM_LABEL,"delay_ms":900000},
        "urine_osmolality_sodium":{"label":URINE_LABEL,"delay_ms":1800000}}
DRY="Mucous membranes appear dry."
SLOWED="Responses are somewhat slowed."
LOSS="I've had some episodes of loose stools recently."
LOW_INTAKE="I've had trouble keeping up with fluids since I felt unwell."
SERUM={"Sodium":"mmol/L","Potassium":"mmol/L","Chloride":"mmol/L","Glucose":"mmol/L","Urea":"mmol/L",
       "Creatinine":"µmol/L","Calculated osmolarity":"mOsm/L","Calculated effective osmolarity":"mOsm/L",
       "Simulated measured serum osmolality":"mOsm/kg"}
URINE={"Urine sodium":"mmol/L","Urine osmolality":"mOsm/kg"}
PAIR_WINDOW_MS=900000


def _measurements(body,expected):
    entries=body.get("measurements")
    if not isinstance(entries,list) or len(entries)!=len(expected):
        return None
    values={}
    for entry in entries:
        if not isinstance(entry,dict):
            return None
        name=entry.get("name");v=entry.get("value")
        if (type(name) is not str or name in values or name not in expected
                or entry.get("unit")!=expected[name] or type(v) not in (int,float)
                or not 0<=v<=1e6 or not math.isfinite(v)):
            return None
        values[name]=v
    return values


def evidence_roles(items):
    roles=set()
    serum=[];urine=[]
    for item in items:
        body=item.get("body")
        if not isinstance(body,dict):
            continue
        if item.get("kind")=="interview":
            text=body.get("answer")
            if isinstance(text,str) and any(x in text for x in (LOSS,LOW_INTAKE)):
                roles.add("loss_history")
        elif item.get("kind")=="examination":
            findings=body.get("findings")
            if isinstance(findings,list) and DRY in findings:
                roles.add("dry_mucosa")
        elif item.get("kind")=="investigation":
            source=item.get("source_ms")
            if type(source) is not int or source<0:
                continue
            if item.get("label")==SERUM_LABEL:
                m=_measurements(body,SERUM)
                if m is None:
                    continue
                effective=2*m["Sodium"]+m["Glucose"]
                if (abs(m["Calculated osmolarity"]-(effective+m["Urea"]))>.051
                        or abs(m["Calculated effective osmolarity"]-effective)>.051):
                    continue
                if m["Sodium"]<135:
                    roles.add("low_sodium")
                    if m["Calculated effective osmolarity"]<275:
                        roles.add("compatible_low_effective_osmolarity")
                        serum.append((source,m))
                if m["Simulated measured serum osmolality"]<275:
                    roles.add("low_simulated_measured_osmolality")
            if item.get("label")==URINE_LABEL:
                m=_measurements(body,URINE)
                if m is not None:
                    urine.append((source,m))
    # Do not join widely separated serum/urine observations or count pending
    # lab orders. The pairing window is illustrative, not clinical guidance.
    for t,_ in serum:
        for u,m in urine:
            if abs(t-u)>PAIR_WINDOW_MS or m["Urine osmolality"]<=100:
                continue
            roles.add("paired_concentrated_urine")
            if m["Urine sodium"]<30:
                roles.add("paired_low_urine_sodium")
            if m["Urine sodium"]>45:
                roles.add("paired_higher_urine_sodium")
    return roles
