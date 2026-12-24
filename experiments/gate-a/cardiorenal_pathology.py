"""Fictional cross-system cardiac-to-renal coupling.

This composition reuses the bounded cardiac state and renal constant-
clearance kinetic model. Cardiac output loss and a separate congestion
susceptibility drive one effective renal perfusion proxy. The cardiac
filling-pressure proxy is not a measurement of renal venous pressure.
Tubular injury is an independent optional component, not inferred from
creatinine or congestion. There is no treatment or clinical calibration.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Mapping

import cardiac_pathology as cardiac
import renal_pathology as renal

COUPLING_BOUNDS={"forward_gain":(0,1.8),"congestion_gain":(0,1.8)}
COUPLING_DEFAULT={"forward_gain":1.1,"congestion_gain":1.2}
COMPONENTS=frozenset((cardiac.SYSTOLIC,cardiac.FILLING,renal.TUBULAR_INJURY))


@dataclass(frozen=True)
class CardiorenalState:
    cardiac:Mapping[str,float]
    renal:Mapping[str,float]
    functional_drive:float


def _bounded(value,low,high):
    return type(value) in (float,int) and low<=value<=high and math.isfinite(value)


def evaluate(selection,*,cardiac_baseline=None,renal_baseline=None,coupling=None,elapsed_hours=24):
    if (not isinstance(selection,Mapping) or any(k not in COMPONENTS or not _bounded(v,1e-12,1)
                                                for k,v in selection.items())):
        raise ValueError("invalid cardiorenal selection")
    if coupling is None:
        coupling={}
    if (not isinstance(coupling,Mapping) or any(k not in COUPLING_BOUNDS or
            not _bounded(v,*COUPLING_BOUNDS[k]) for k,v in coupling.items())):
        raise ValueError("invalid cardiorenal coupling")
    if not _bounded(elapsed_hours,0,72):
        raise ValueError("invalid cardiorenal kinetic time")
    if renal_baseline is None:
        renal_baseline={}
    if not isinstance(renal_baseline,Mapping) or "elapsed_hours" in renal_baseline:
        raise ValueError("invalid cardiorenal renal baseline")
    coefficients={**COUPLING_DEFAULT,**coupling}
    heart_selection={k:v for k,v in selection.items() if k in cardiac.COMPONENTS}
    heart=cardiac.evaluate(heart_selection,cardiac_baseline).values
    # Forward and backward contributors are independent, bounded and combine
    # into one loss of perfusion reserve. Not a numerical renal pressure.
    forward=max(0,1-heart["output_fraction"])
    if forward<1e-12:
        forward=0.0
    congestion=heart["congestion_index"]
    drive=-math.expm1(-(coefficients["forward_gain"]*forward+
                       coefficients["congestion_gain"]*congestion))
    renal_selection={}
    if drive>0:
        renal_selection[renal.HYPOPERFUSION]=drive
    if renal.TUBULAR_INJURY in selection:
        renal_selection[renal.TUBULAR_INJURY]=selection[renal.TUBULAR_INJURY]
    kidney=renal.evaluate(renal_selection,{**renal_baseline,"elapsed_hours":elapsed_hours}).values
    return CardiorenalState(heart,kidney,drive)


def observations(selection,*,cardiac_baseline=None,renal_baseline=None,coupling=None,elapsed_hours=24):
    combined=evaluate(selection,cardiac_baseline=cardiac_baseline,renal_baseline=renal_baseline,
                      coupling=coupling,elapsed_hours=elapsed_hours)
    # Cardiac state owns every circulation observation. The renal model's
    # alternative single-system vital proxies are not released or combined.
    heart=cardiac.observations({k:v for k,v in selection.items() if k in cardiac.COMPONENTS},cardiac_baseline)
    kidney=combined.renal
    return {**heart,**{key:round(kidney[key],decimals) for key,decimals in (
        ("creatinine",1),("urea_nitrogen",1),("urine_output",2),("potassium",2),("serum_total_co2",1))}}
