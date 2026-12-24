"""Bounded fictional hepatobiliary mechanism, not a clinical estimator.

ALT/AST release and ALP/GGT induction are authored proxies. A shared
bilirubin pool is derived from relative clearance and direct fraction;
no specific viral, drug, stone, obstructive-site or liver-failure diagnosis
is represented. Coefficients and reference limits are illustrative.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Mapping

from pathology_composition import Component, Effect, Rule, Variable, compose

CELLULAR="hepatocellular_injury"
EXCRETION="biliary_excretion_impairment"
ALT_ULN=40
ALP_ULN=120

VARIABLES={
    "cellular_drive":Variable("1",0,1,0),
    "excretion_drive":Variable("1",0,1,0),
    "baseline_alt":Variable("U/L",12,40,25),
    "baseline_ast":Variable("U/L",12,40,25),
    "baseline_alp":Variable("U/L",50,120,85),
    "baseline_ggt":Variable("U/L",10,48,25),
    "alt_gain":Variable("1",.45,1.5,1),
    "ast_gain":Variable("1",.45,1.5,1),
    "alp_gain":Variable("1",.45,1.5,1),
    "ggt_gain":Variable("1",.45,1.5,1),
    "baseline_total_bilirubin":Variable("umol/L",8,17,12),
    "baseline_direct_fraction":Variable("1",.15,.30,.22),
    "retention_gain":Variable("1",.6,1.5,1),
    "alt":Variable("U/L",12,1750),
    "ast":Variable("U/L",12,1100),
    "alp":Variable("U/L",50,900),
    "ggt":Variable("U/L",10,600),
    "bilirubin_clearance_fraction":Variable("1",.12,1),
    "total_bilirubin":Variable("umol/L",8,130),
    "direct_fraction":Variable("1",.15,.95),
    "direct_bilirubin":Variable("umol/L",1,125),
    "indirect_bilirubin":Variable("umol/L",.5,50),
}
BASELINE_KEYS={k for k,spec in VARIABLES.items() if spec.baseline is not None
               and k not in {"cellular_drive","excretion_drive"}}
COMPONENTS={
    CELLULAR:Component((Effect("cellular_drive","1",1),)),
    EXCRETION:Component((Effect("excretion_drive","1",1),)),
}
RULES=(
    Rule("alt",("baseline_alt","alt_gain","cellular_drive","excretion_drive"),"U/L",
         lambda v:v["baseline_alt"]+v["alt_gain"]*(650*v["cellular_drive"]+
                  250*v["excretion_drive"]+120*v["cellular_drive"]*v["excretion_drive"])),
    Rule("ast",("baseline_ast","ast_gain","cellular_drive","excretion_drive"),"U/L",
         lambda v:v["baseline_ast"]+v["ast_gain"]*(430*v["cellular_drive"]+
                  190*v["excretion_drive"]+70*v["cellular_drive"]*v["excretion_drive"])),
    Rule("alp",("baseline_alp","alp_gain","cellular_drive","excretion_drive"),"U/L",
         lambda v:v["baseline_alp"]+v["alp_gain"]*(80*v["cellular_drive"]+
                  350*v["excretion_drive"]+60*v["cellular_drive"]*v["excretion_drive"])),
    Rule("ggt",("baseline_ggt","ggt_gain","cellular_drive","excretion_drive"),"U/L",
         lambda v:v["baseline_ggt"]+v["ggt_gain"]*(60*v["cellular_drive"]+
                  240*v["excretion_drive"]+30*v["cellular_drive"]*v["excretion_drive"])),
    Rule("bilirubin_clearance_fraction",("cellular_drive","excretion_drive","retention_gain"),"1",
         lambda v:1/(1+v["retention_gain"]*(.9*v["cellular_drive"]+3.4*v["excretion_drive"]))),
    Rule("total_bilirubin",("baseline_total_bilirubin","bilirubin_clearance_fraction"),"umol/L",
         lambda v:v["baseline_total_bilirubin"]/v["bilirubin_clearance_fraction"]),
    Rule("direct_fraction",("baseline_direct_fraction","cellular_drive","excretion_drive"),"1",
         lambda v:v["baseline_direct_fraction"]+.15*v["cellular_drive"]+.48*v["excretion_drive"]),
    Rule("direct_bilirubin",("total_bilirubin","direct_fraction"),"umol/L",
         lambda v:v["total_bilirubin"]*v["direct_fraction"]),
    Rule("indirect_bilirubin",("total_bilirubin","direct_bilirubin"),"umol/L",
         lambda v:v["total_bilirubin"]-v["direct_bilirubin"]),
)


def evaluate(selection,baseline=None):
    if baseline is None:
        baseline={}
    if (not isinstance(baseline,Mapping) or any(k not in BASELINE_KEYS or value is None
                                               for k,value in baseline.items())):
        raise ValueError("invalid hepatobiliary baseline")
    variables={**VARIABLES,**{k:replace(VARIABLES[k],baseline=value) for k,value in baseline.items()}}
    return compose(selection,variables,COMPONENTS,RULES)


def observations(selection,baseline=None):
    v=evaluate(selection,baseline).values
    alt,ast,alp,ggt=(round(v[k]) for k in ("alt","ast","alp","ggt"))
    direct,indirect=(round(v[k],1) for k in ("direct_bilirubin","indirect_bilirubin"))
    return {"alt":alt,"ast":ast,"alp":alp,"ggt":ggt,
            "direct_bilirubin":direct,"indirect_bilirubin":indirect,
            "total_bilirubin":round(direct+indirect,1),
            "liver_r_ratio":round((alt/ALT_ULN)/(alp/ALP_ULN),2)}
