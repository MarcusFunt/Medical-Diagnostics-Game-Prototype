"""Pure fictional hepatobiliary marker interpretation of released data."""
from __future__ import annotations

import math
import hepatic_pathology as mechanism

ENZYME_LABEL="Liver enzymes"
BILIRUBIN_LABEL="Bilirubin fractionation"
PANELS={"liver_enzymes":{"label":ENZYME_LABEL,"delay_ms":1800000},
        "bilirubin_fractionation":{"label":BILIRUBIN_LABEL,"delay_ms":1800000}}
ICTERUS="Scleral icterus is visible."
TENDERNESS="Mild right upper quadrant tenderness."
ENZYMES={"ALT":"U/L","AST":"U/L","Alkaline phosphatase":"U/L","GGT":"U/L","ALT/ALP R ratio":"1"}
BILIRUBIN={"Total bilirubin":"µmol/L","Direct bilirubin":"µmol/L","Indirect bilirubin":"µmol/L"}

def _number(value):
    return type(value) in (int,float) and 0<=value<=1e6 and math.isfinite(value)


def _measurements(body,expected):
    entries=body.get("measurements")
    if not isinstance(entries,list) or len(entries)!=len(expected):
        return None
    values={}
    for entry in entries:
        if not isinstance(entry,dict):
            return None
        name=entry.get("name")
        if (type(name) is not str or name in values or name not in expected
                or entry.get("unit")!=expected[name] or not _number(entry.get("value"))):
            return None
        values[name]=entry["value"]
    return values


def evidence_roles(items):
    roles=set()
    for item in items:
        body=item.get("body")
        if not isinstance(body,dict):
            continue
        if item.get("kind")=="interview":
            text=body.get("answer")
            if isinstance(text,str) and any(x in text for x in (
                "My skin has been itching more than usual","My urine looks darker than usual",
                "My stools look paler than usual","yellowish tinge to my eyes",
                "I've had some discomfort under my right ribs")):
                roles.add("compatible_subjective_clue")
        if item.get("kind")=="examination":
            findings=body.get("findings")
            if isinstance(findings,list) and any(x in findings for x in (ICTERUS,TENDERNESS)):
                roles.add("compatible_exam_clue")
        if item.get("kind")!="investigation":
            continue
        if item.get("label")==ENZYME_LABEL:
            m=_measurements(body,ENZYMES)
            if m is None or m["Alkaline phosphatase"]<=0:
                continue
            alt,alp,r=m["ALT"],m["Alkaline phosphatase"],m["ALT/ALP R ratio"]
            if abs(r-(alt/mechanism.ALT_ULN)/(alp/mechanism.ALP_ULN))>.0051:
                continue
            if alt>mechanism.ALT_ULN or alp>mechanism.ALP_ULN or m["GGT"]>48 or m["AST"]>40:
                roles.add("abnormal_liver_enzymes")
            if alt>mechanism.ALT_ULN and r>=2:
                roles.add("compatible_cellular_pattern")
            if alp>mechanism.ALP_ULN and m["GGT"]>48:
                roles.add("compatible_excretory_enzymes")
        if item.get("label")==BILIRUBIN_LABEL:
            m=_measurements(body,BILIRUBIN)
            if m is None:
                continue
            total,direct,indirect=(m[k] for k in ("Total bilirubin","Direct bilirubin","Indirect bilirubin"))
            if abs(total-direct-indirect)>.051 or direct>total or indirect>total:
                continue
            if total>17:
                roles.add("raised_bilirubin")
                if direct>total*.5:
                    roles.add("direct_predominant_bilirubin")
    return roles
