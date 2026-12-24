"""Visible nutritional marker roles for fictional grading, never clinical diagnostic rules."""
import math
VITAMIN_PANEL='nutritional_vitamin_markers';FUNCTIONAL_PANEL='nutritional_functional_markers'
VITAMIN_LABEL='Vitamin B12 and folate';FUNCTIONAL_LABEL='Functional vitamin markers and creatinine'
VITAMINS={'Vitamin B12':{'pmol/L'},'Folate':{'nmol/L'}}
FUNCTIONAL={'Methylmalonic acid':{'umol/L','µmol/L'},'Homocysteine':{'umol/L','µmol/L'},'Creatinine':{'umol/L','µmol/L'}}
FERRITIN={'Ferritin':{'ug/L','µg/L'}}
CBC={'Haemoglobin':{'g/L'},'MCV':{'fL'},'White cell count':{'10*9/L','×10⁹/L','x10⁹/L'},
     'Red cell count':{'10*12/L','10¹²/L'},'Haematocrit':{'%'},'MCH':{'pg'},'MCHC':{'g/L'},'Platelet count':{'10*9/L','×10⁹/L','x10⁹/L'}}
PAIR_MS=900000  # fictional source-time pairing limit only


def readings(body,expected):
 if not isinstance(body,dict) or not isinstance(body.get('measurements'),list) or len(body['measurements'])!=len(expected):return None
 values={}
 for item in body['measurements']:
  if not isinstance(item,dict):return None
  name=item.get('name');value=item.get('value')
  if type(name) is not str or name not in expected or name in values or type(item.get('unit')) is not str or item['unit'] not in expected[name] or type(value) not in (int,float) or not 0<value<=1e5 or not math.isfinite(value):return None
  values[name]=value
 return values


def evidence_roles(items,sex):
 if sex not in {'female','male'}:raise ValueError('invalid fictional reference context')
 roles=set();vitamins=[];functional=[]
 for item in items:
  if not isinstance(item,dict) or item.get('kind')!='investigation':continue
  source=item.get('source_ms');body=item.get('body');label=item.get('label')
  if type(source) is not int or not 0<=source<=2**31-1:continue
  if label==VITAMIN_LABEL:
   v=readings(body,VITAMINS)
   if v is None:continue
   vitamins.append((source,v))
   if v['Vitamin B12']<170:roles.add('low_b12_marker')
   if v['Folate']<9:roles.add('low_folate_marker')
  elif label==FUNCTIONAL_LABEL:
   v=readings(body,FUNCTIONAL)
   if v is None:continue
   functional.append((source,v))
   if v['Methylmalonic acid']>.44:roles.add('higher_mma_marker')
   if v['Homocysteine']>15.5:roles.add('higher_hcy_marker')
   if v['Creatinine']>115 and (v['Methylmalonic acid']>.44 or v['Homocysteine']>15.5):roles.add('compatible_renal_context')
  elif label=='Serum ferritin':
   v=readings(body,FERRITIN)
   if v is not None and v['Ferritin']<24:roles.add('low_ferritin_marker')
  elif label=='Full blood count':
   v=readings(body,CBC)
   if v is not None and v['Haemoglobin']<(120 if sex=='female' else 130):roles.add('low_hb_marker')
 # Do not combine quantities from temporally incompatible source samples.
 for t,v in vitamins:
  for u,f in functional:
   if abs(t-u)>PAIR_MS:continue
   if v['Vitamin B12']<170 and f['Methylmalonic acid']>.44:roles.add('compatible_cobalamin_pair')
   if v['Folate']<9 and f['Homocysteine']>15.5:roles.add('compatible_folate_pair')
 return roles
