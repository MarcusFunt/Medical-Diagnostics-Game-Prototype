"""Bounded chronic nutritional and renal-marker composition for fictional assessment.

Qualitative mechanisms only, not a clinical kinetic model or diagnostic rule.
One marrow reserve supplies a single CBC, and B12 neurological susceptibility
is independent of hematological response. All numerical gains are authored.
"""
from dataclasses import replace
from typing import Mapping
from pathology_composition import Component, Effect, Rule, Variable, compose
B12='cobalamin_deficit_pattern';FOLATE='folate_deficit_pattern';IRON='nutritional_iron_store_deficit';RENAL='renal_marker_clearance_confound'
VARIABLES={
 'b12_drive':Variable('1',0,1,0),'folate_drive':Variable('1',0,1,0),'iron_drive':Variable('1',0,1,0),'renal_drive':Variable('1',0,1,0),
 'baseline_hb':Variable('g/L',125,159,142),'baseline_mcv':Variable('fL',84,94,89),'baseline_mchc':Variable('g/L',319,350,333),
 'baseline_wbc':Variable('10*9/L',4.8,8.5,6.6),'baseline_platelets':Variable('10*9/L',190,335,260),
 'baseline_b12':Variable('pmol/L',220,590,390),'baseline_folate':Variable('nmol/L',11,30,19),
 'baseline_mma':Variable('umol/L',.12,.29,.2),'baseline_hcy':Variable('umol/L',5,13,9),
 'baseline_ferritin':Variable('ug/L',30,120,70),'baseline_creatinine':Variable('umol/L',55,105,78),
 'marrow_sensitivity':Variable('1',.18,1,.65),'macro_sensitivity':Variable('1',.2,1.15,.85),'neuro_sensitivity':Variable('1',.35,1.25,1),
 'baseline_heart_rate':Variable('1/min',64,84,74),'baseline_temperature':Variable('Cel',36.2,37.3,36.8),
 'baseline_respiratory_rate':Variable('1/min',13,19,16),'baseline_saturation':Variable('%',95,99,97),
 'baseline_systolic':Variable('mmHg',108,136,122),'baseline_diastolic':Variable('mmHg',62,84,73),
 'one_carbon_deficit':Variable('1',0,1),'iron_store_reserve':Variable('1',0,1),'marrow_reserve':Variable('1',.05,1),
 'neuro_susceptibility':Variable('1',0,1.25),'haemoglobin':Variable('g/L',45,159),'mcv':Variable('fL',62,126),
 'mchc_intended':Variable('g/L',295,350),'white_cells':Variable('10*9/L',2,9),'platelets':Variable('10*9/L',90,400),
 'serum_b12':Variable('pmol/L',20,590),'serum_folate':Variable('nmol/L',1.8,30),'mma':Variable('umol/L',.12,2),
 'homocysteine':Variable('umol/L',5,50),'ferritin':Variable('ug/L',3,160),'creatinine':Variable('umol/L',55,210),
 'heart_rate':Variable('1/min',64,120),'temperature':Variable('Cel',36.2,37.3),'respiratory_rate':Variable('1/min',13,24),
 'oxygen_saturation':Variable('%',95,99),'systolic_pressure':Variable('mmHg',108,136),'diastolic_pressure':Variable('mmHg',62,84),
}
BASELINE_KEYS=frozenset(k for k in VARIABLES if k.startswith('baseline_') or k.endswith('_sensitivity'))
COMPONENTS={k:Component((Effect(drive,'1',1),)) for k,drive in ((B12,'b12_drive'),(FOLATE,'folate_drive'),(IRON,'iron_drive'),(RENAL,'renal_drive'))}
RULES=(
 Rule('one_carbon_deficit',('b12_drive','folate_drive'),'1',lambda v:1-(1-.75*v['b12_drive'])*(1-.70*v['folate_drive'])),
 Rule('iron_store_reserve',('iron_drive',),'1',lambda v:1-v['iron_drive']),
 Rule('marrow_reserve',('one_carbon_deficit','marrow_sensitivity','iron_store_reserve'),'1',lambda v:1-.49*v['one_carbon_deficit']*v['marrow_sensitivity']-.39*(1-v['iron_store_reserve'])),
 Rule('neuro_susceptibility',('b12_drive','neuro_sensitivity'),'1',lambda v:v['b12_drive']*v['neuro_sensitivity']),
 Rule('haemoglobin',('baseline_hb','marrow_reserve'),'g/L',lambda v:v['baseline_hb']-85*(1-v['marrow_reserve'])),
 Rule('mcv',('baseline_mcv','one_carbon_deficit','macro_sensitivity','iron_store_reserve'),'fL',lambda v:v['baseline_mcv']+27*v['one_carbon_deficit']*v['macro_sensitivity']-19*(1-v['iron_store_reserve'])),
 Rule('mchc_intended',('baseline_mchc','iron_store_reserve'),'g/L',lambda v:v['baseline_mchc']-19*(1-v['iron_store_reserve'])),
 Rule('white_cells',('baseline_wbc','one_carbon_deficit','marrow_sensitivity'),'10*9/L',lambda v:v['baseline_wbc']-2.35*v['one_carbon_deficit']*v['marrow_sensitivity']),
 Rule('platelets',('baseline_platelets','one_carbon_deficit','marrow_sensitivity','iron_store_reserve'),'10*9/L',lambda v:v['baseline_platelets']-88*v['one_carbon_deficit']*v['marrow_sensitivity']+45*(1-v['iron_store_reserve'])),
 Rule('serum_b12',('baseline_b12','b12_drive'),'pmol/L',lambda v:v['baseline_b12']*(1-.86*v['b12_drive'])),
 Rule('serum_folate',('baseline_folate','folate_drive'),'nmol/L',lambda v:v['baseline_folate']*(1-.81*v['folate_drive'])),
 Rule('mma',('baseline_mma','b12_drive','renal_drive'),'umol/L',lambda v:v['baseline_mma']+.85*v['b12_drive']+.55*v['renal_drive']),
 Rule('homocysteine',('baseline_hcy','b12_drive','folate_drive','renal_drive'),'umol/L',lambda v:v['baseline_hcy']+11*v['b12_drive']+12*v['folate_drive']+8*v['renal_drive']),
 Rule('ferritin',('baseline_ferritin','iron_store_reserve','one_carbon_deficit'),'ug/L',lambda v:v['baseline_ferritin']*(.14+.86*v['iron_store_reserve'])+24*v['one_carbon_deficit']),
 Rule('creatinine',('baseline_creatinine','renal_drive'),'umol/L',lambda v:v['baseline_creatinine']+92*v['renal_drive']),
 Rule('heart_rate',('baseline_heart_rate','baseline_hb','haemoglobin'),'1/min',lambda v:v['baseline_heart_rate']+.32*(v['baseline_hb']-v['haemoglobin'])),
 Rule('respiratory_rate',('baseline_respiratory_rate','marrow_reserve'),'1/min',lambda v:v['baseline_respiratory_rate']+4*(1-v['marrow_reserve'])),
 Rule('temperature',('baseline_temperature',),'Cel',lambda v:v['baseline_temperature']),
 Rule('oxygen_saturation',('baseline_saturation',),'%',lambda v:v['baseline_saturation']),
 Rule('systolic_pressure',('baseline_systolic',),'mmHg',lambda v:v['baseline_systolic']),
 Rule('diastolic_pressure',('baseline_diastolic',),'mmHg',lambda v:v['baseline_diastolic']),
)

def evaluate(selection,baseline=None):
 if baseline is None:baseline={}
 if not isinstance(baseline,Mapping) or any(k not in BASELINE_KEYS or v is None for k,v in baseline.items()):raise ValueError('invalid nutritional baseline')
 return compose(selection,{**VARIABLES,**{k:replace(VARIABLES[k],baseline=v) for k,v in baseline.items()}},COMPONENTS,RULES)

def observations(selection,baseline=None):
 v=evaluate(selection,baseline).values;hb=round(v['haemoglobin'],1);mcv=round(v['mcv'],1)
 rbc=round(1000*hb/(v['mchc_intended']*mcv),2);hct=round(rbc*mcv/10,1)
 return {'haemoglobin':hb,'mcv':mcv,'red_cells':rbc,'haematocrit':hct,'mch':round(hb/rbc,1),'mchc':round(hb*100/hct,1),
  **{k:round(v[k],n) for k,n in (('white_cells',2),('platelets',0),('serum_b12',1),('serum_folate',1),('mma',3),('homocysteine',1),('ferritin',1),('creatinine',1),('heart_rate',0),('temperature',1),('respiratory_rate',0),('oxygen_saturation',0),('systolic_pressure',0),('diastolic_pressure',0))}}
