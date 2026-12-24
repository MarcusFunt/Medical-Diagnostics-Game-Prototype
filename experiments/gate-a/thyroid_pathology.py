"""Authored thyroid feedback and peripheral conversion proxies for fictional cases.

This is not a physiological endocrine solver, assay calibration, or diagnosis
algorithm. The model describes a bounded equilibrium-like marker relationship;
its six-hour changes are illustrative, not hormone pharmacokinetics.
"""
from dataclasses import replace
from typing import Mapping
import math
from pathology_composition import Component, Effect, Rule, Variable, compose

PRIMARY='primary_thyroid_reserve_deficit'
CENTRAL='central_thyroid_drive_deficit'
EXCESS='thyroid_hormone_excess'
ILLNESS='illness_related_conversion_change'
ORIGINS=(PRIMARY,CENTRAL,EXCESS)

VARIABLES={
 'primary_drive':Variable('1',0,1,0),'central_drive':Variable('1',0,1,0),'excess_drive':Variable('1',0,1,0),'illness_drive':Variable('1',0,1,0),
 'baseline_ft4':Variable('pmol/L',12,19,15.5),'baseline_ft3':Variable('pmol/L',3.4,5.9,4.7),'baseline_tsh':Variable('mIU/L',.8,3.8,2.1),
 'feedback_gain':Variable('1',3.0,6.1,4.7),'thyroid_sensitivity':Variable('1',.8,1.15,1),
 'conversion_sensitivity':Variable('1',.6,1.0,.8),'baseline_heart_rate':Variable('1/min',63,89,75),
 'baseline_systolic':Variable('mmHg',108,136,122),'baseline_diastolic':Variable('mmHg',66,84,75),
 'baseline_temperature':Variable('Cel',36.2,37.3,36.8),'baseline_respiratory_rate':Variable('1/min',13,19,16),
 'baseline_saturation':Variable('%',95,99,97),'ft4_ratio':Variable('1',.12,2.6),
 'conversion_proxy':Variable('1',.35,1),'ft3_ratio':Variable('1',.05,2.4),'feedback_proxy':Variable('1',.0001,300),
 'tsh':Variable('mIU/L',.01,250),'free_t4':Variable('pmol/L',1.8,50),'free_t3':Variable('pmol/L',.2,15),
 'metabolic_proxy':Variable('1',-.95,1.4),'heart_rate':Variable('1/min',35,140),
 'systolic_pressure':Variable('mmHg',85,170),'diastolic_pressure':Variable('mmHg',45,105),
 'temperature':Variable('Cel',35.3,38.5),'respiratory_rate':Variable('1/min',10,30),'oxygen_saturation':Variable('%',95,99),
}
BASELINE_KEYS=frozenset(k for k in VARIABLES if k.startswith('baseline_') or k in ('feedback_gain','thyroid_sensitivity','conversion_sensitivity'))
COMPONENTS={key:Component((Effect(drive,'1',1),)) for key,drive in ((PRIMARY,'primary_drive'),(CENTRAL,'central_drive'),(EXCESS,'excess_drive'),(ILLNESS,'illness_drive'))}
RULES=(
 Rule('ft4_ratio',('primary_drive','central_drive','excess_drive','illness_drive','thyroid_sensitivity'),'1',
      lambda v:(1-.64*v['primary_drive']*v['thyroid_sensitivity']-.57*v['central_drive']*v['thyroid_sensitivity']+1.25*v['excess_drive']*v['thyroid_sensitivity'])*(1-.19*v['illness_drive'])),
 Rule('conversion_proxy',('illness_drive','conversion_sensitivity'),'1',lambda v:1-.63*v['illness_drive']*v['conversion_sensitivity']),
 Rule('ft3_ratio',('ft4_ratio','conversion_proxy'),'1',lambda v:v['ft4_ratio']**.76*v['conversion_proxy']),
 Rule('feedback_proxy',('ft4_ratio','feedback_gain','central_drive'),'1',lambda v:math.exp(v['feedback_gain']*(1-v['ft4_ratio'])*(1-v['central_drive']))),
 Rule('tsh',('baseline_tsh','feedback_proxy','central_drive','illness_drive'),'mIU/L',
      lambda v:max(.01,min(250,v['baseline_tsh']*v['feedback_proxy']*(1-.89*v['central_drive'])*(1-.57*v['illness_drive'])))),
 Rule('free_t4',('baseline_ft4','ft4_ratio'),'pmol/L',lambda v:v['baseline_ft4']*v['ft4_ratio']),
 Rule('free_t3',('baseline_ft3','ft3_ratio'),'pmol/L',lambda v:v['baseline_ft3']*v['ft3_ratio']),
 Rule('metabolic_proxy',('ft3_ratio',),'1',lambda v:v['ft3_ratio']-1),
 Rule('heart_rate',('baseline_heart_rate','metabolic_proxy','illness_drive'),'1/min',lambda v:v['baseline_heart_rate']+25*v['metabolic_proxy']+12*v['illness_drive']),
 Rule('systolic_pressure',('baseline_systolic','metabolic_proxy'),'mmHg',lambda v:v['baseline_systolic']+10*v['metabolic_proxy']),
 Rule('diastolic_pressure',('baseline_diastolic','metabolic_proxy'),'mmHg',lambda v:v['baseline_diastolic']-6*v['metabolic_proxy']),
 Rule('temperature',('baseline_temperature','metabolic_proxy','illness_drive'),'Cel',lambda v:v['baseline_temperature']+.48*v['metabolic_proxy']+.35*v['illness_drive']),
 Rule('respiratory_rate',('baseline_respiratory_rate','metabolic_proxy','illness_drive'),'1/min',lambda v:v['baseline_respiratory_rate']+2*v['metabolic_proxy']+3*v['illness_drive']),
 Rule('oxygen_saturation',('baseline_saturation',),'%',lambda v:v['baseline_saturation']),
)

def evaluate(selection,baseline=None):
    if baseline is None:baseline={}
    if not isinstance(selection,Mapping) or len(set(selection)&set(ORIGINS))>1:raise ValueError('conflicting thyroid origin pattern')
    if not isinstance(baseline,Mapping) or any(k not in BASELINE_KEYS or v is None for k,v in baseline.items()):raise ValueError('invalid thyroid baseline')
    variables={**VARIABLES,**{k:replace(VARIABLES[k],baseline=v) for k,v in baseline.items()}}
    return compose(selection,variables,COMPONENTS,RULES)

def observations(selection,baseline=None):
    v=evaluate(selection,baseline).values
    return {k:round(v[k],n) for k,n in (('tsh',3),('free_t4',2),('free_t3',2),('heart_rate',0),('temperature',1),('respiratory_rate',0),('oxygen_saturation',0),('systolic_pressure',0),('diastolic_pressure',0))}
