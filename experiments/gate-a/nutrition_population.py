"""Fictional nutrient-marker and neurological-report population, no prevalence claims."""
import hashlib
import nutrition_pathology as model
VERSION='adult-nutrition-v17';HORIZON_MS=21600000
PATTERNS=((model.B12,),(model.FOLATE,),(model.IRON,),(model.RENAL,),(model.B12,model.IRON),(model.FOLATE,model.IRON),(model.B12,model.RENAL),(model.FOLATE,model.RENAL),(model.B12,model.FOLATE))

def _draw(seed,key,a,b):return round(a+(b-a)*int.from_bytes(hashlib.sha256(f'{VERSION}:{seed}:{key}'.encode('ascii')).digest()[:8],'big')/2**64,6)

def profile(seed):
 if type(seed) is not int or not 0<=seed<=2**31-1:raise ValueError('invalid nutrition seed')
 draw=lambda k,a,b:_draw(seed,k,a,b)
 sex='female' if draw('sex',0,1)<.5 else 'male';selected=PATTERNS[seed%len(PATTERNS)]
 severity={k:draw('severity:'+k,.20,.95 if len(selected)==1 else .88) for k in selected}
 baseline={k:draw('baseline:'+k,model.VARIABLES[k].minimum,model.VARIABLES[k].maximum) for k in sorted(model.BASELINE_KEYS)}
 baseline['baseline_hb']=draw('sex-specific-baseline-hb',127 if sex=='female' else 138,149 if sex=='female' else 159)
 v=model.evaluate(severity,baseline).values;n=v['neuro_susceptibility'];deficit=1-v['marrow_reserve'];renal=v['renal_drive']
 symptom=lambda key,p:draw(key,0,1)<min(.9,p)
 q={'baseline':baseline,'onset_days':int(draw('onset_days',10,140.999999)),
    'paresthesia_report':symptom('paresthesia_report',.12+.60*n+.10*renal),'imbalance_report':symptom('imbalance_report',.08+.36*n+.10*renal),
    'concentration_report':symptom('concentration_report',.15+.30*n+.18*deficit+.10*renal),'fatigue_report':symptom('fatigue_report',.50+.32*deficit),
    'diet_report':symptom('diet_report',.19+.23*max(severity.get(model.B12,0),severity.get(model.FOLATE,0),severity.get(model.IRON,0))),
    'tongue_report':symptom('tongue_report',.10+.28*v['one_carbon_deficit']),
    'pallor_observed':symptom('pallor_observed',.08+.68*deficit),
    'sensation_reduced':symptom('sensation_reduced',.06+.46*n+.09*renal),'gait_unsteady':symptom('gait_unsteady',.05+.32*n+.08*renal)}
 return {'age':int(draw('age',30,68.999999)),'sex':sex,'variation':int(draw('variation',0,4.999999)),'pathologies':severity,'phenotype':q}

def trajectory(profile,time_ms):
 if type(time_ms) is not int or not 0<=time_ms<=2**31-1:raise ValueError('invalid nutritional time')
 # Chronic authored state remains fixed over the brief encounter. No invented
 # short-term marrow or vitamin response, and no treatment is simulated.
 return model.observations(profile['pathologies'],profile['phenotype']['baseline'])

def symptom_report(profile):
 q=profile['phenotype']
 return {'presenting':"I've been feeling unlike myself lately.",'fatigue':"I've had much less energy than usual." if q['fatigue_report'] else "I don't think my energy has changed much.",
 'onset':f"I've noticed these changes over roughly {q['onset_days']} days.",
 'paresthesia':"I've had tingling in my fingers or feet from time to time." if q['paresthesia_report'] else "I haven't noticed new tingling or numbness.",
 'imbalance':"I've felt a little less steady when walking." if q['imbalance_report'] else "I haven't noticed a change in my balance.",
 'concentration':"I've found concentration harder lately." if q['concentration_report'] else "I haven't noticed new difficulty concentrating.",
 'diet':"My meals have been less regular than usual." if q['diet_report'] else "My meals have been much as usual.",
 'tongue_discomfort':"My tongue has felt a bit sore at times." if q['tongue_report'] else "I haven't noticed a sore tongue."}
