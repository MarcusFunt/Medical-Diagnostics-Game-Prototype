"""Bounded fictional CSF compartment estimates for educational cases.

No laboratory procedures are simulated. Concentrations and counts are
illustrative, and the independent drivers are not clinical prediction rules.
"""
import math
from types import MappingProxyType

TAU_H=MappingProxyType({"neutrophilic":6,"lymphocytic":18,"barrier":24,"intrathecal":72,
    "systemic_igg":48,"root_injury":24,"blood":2,"contamination":1,"pressure":6,
    "malignant":48,"glucose_use":6,"lactate":6})
PATHOGENS=("hsv1","hsv2","vzv","enterovirus","parechovirus","cmv","pneumococcus",
           "meningococcus","haemophilus","listeria","group_b_strep","e_coli_k1")
NEURAL=("nmdar","lgi1","caspr2","gabab","ampa")
SERUM_NEURAL=tuple("serum_"+k for k in (*NEURAL,"aqp4","mog"))
EXTRA=("cryptococcal_antigen","vdrl","lyme_index","gram_stain","bacterial_culture")
RESULT=frozenset(("negative","positive","indeterminate"))
PATTERNS=frozenset(("negative","restricted","matched","mixed"))
CYTOLOGY=frozenset(("negative","atypical","malignant"))
FLOW=frozenset(("negative","clonal","indeterminate"))
SPECTRO=frozenset(("negative","present","equivocal"))

def clip(x,a,b):return min(b,max(a,x))

def evaluate(mechanisms,durations,serum,seed_fraction=0.5):
    if (not isinstance(mechanisms,dict) or not isinstance(durations,dict)
        or set(mechanisms)!=set(durations) or not set(mechanisms)<=set(TAU_H)
        or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<v<=1 for v in mechanisms.values())
        or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=87600 for v in durations.values())
        or not isinstance(serum,dict) or any(type(serum.get(k)) not in (int,float) or not math.isfinite(serum[k])
             or not lo<=serum[k]<=hi for k,lo,hi in (("glucose",1,60),("albumin",5,65),("igg",2,40)))
        or type(seed_fraction) not in (int,float) or not math.isfinite(seed_fraction) or not 0<=seed_fraction<=1):
        raise ValueError("invalid CSF state")
    drive={k:v*-math.expm1(-durations[k]/TAU_H[k]) for k,v in mechanisms.items()}
    d=lambda k:drive.get(k,0)
    neut=d("neutrophilic");lymph=d("lymphocytic");root=d("root_injury")
    blood=d("blood");tap=d("contamination");barrier=d("barrier")
    wbc=round(1+2*seed_fraction+1900*neut+220*lymph+30*d("malignant")+8*blood)
    pn=clip(.06+.86*neut/(neut+lymph+.08),0,.96)
    pl=clip(.55+.35*lymph/(neut+lymph+.08)-.46*neut/(neut+lymph+.08),0,1-pn)
    neut_count=round(wbc*pn)
    lymph_count=min(wbc-neut_count,round(wbc*pl))
    mono_count=wbc-neut_count-lymph_count
    rbc4=round(18000*blood+1200*tap)
    rbc1=round(18000*blood+8500*tap)
    q=clip(4.0+2.0*seed_fraction+17*barrier+20*root+min(4,rbc4/3000),2,40)
    albumin=serum["albumin"]*q  # mg/L, with q expressed in 10^-3
    index=clip(.54+.07*seed_fraction+.68*d("intrathecal"),.4,1.8)
    igg=index*albumin*serum["igg"]/serum["albumin"]
    serum_kappa=9+6*seed_fraction
    kappa=serum_kappa*(q/1000)*(1.2+18*d("intrathecal"))
    kappa_index=(kappa/serum_kappa)/(q/1000)
    protein=albumin/10+igg/10+12+5*seed_fraction+9*d("malignant")
    ratio=clip(.62+.04*seed_fraction-.52*d("glucose_use"),.12,.8)
    lactate=1.35+.65*seed_fraction+3.8*d("lactate")+1.1*blood
    pressure=12+6*seed_fraction+22*d("pressure")+3*barrier
    age=durations.get("blood",0)
    xanth= "present" if blood>.25 and age>=12 else "equivocal" if blood>.1 and age>=6 else "negative"
    local=d("intrathecal")>.32;systemic=d("systemic_igg")>.35
    ocb="mixed" if local and systemic else "restricted" if local else "matched" if systemic else "negative"
    return {"wbc":wbc,"neut":neut_count,"lymph":lymph_count,"mono":mono_count,
      "rbc_first":rbc1,"rbc_final":rbc4,"protein":protein,"glucose":serum["glucose"]*ratio,
      "serum_glucose":serum["glucose"],"glucose_ratio":ratio,"lactate":lactate,
      "albumin":albumin,"serum_albumin":serum["albumin"],"igg":igg,"serum_igg":serum["igg"],
      "albumin_quotient":q,"igg_index":igg*serum["albumin"]/(serum["igg"]*albumin),
      "kappa":kappa,"serum_kappa":serum_kappa,"kappa_index":kappa_index,
      "opening_pressure":pressure,"xanthochromia":xanth,"ocb":ocb}
