"""Versioned synthetic thyroid-axis population. All draws are authored, not prevalence."""
import hashlib
import thyroid_pathology as model
VERSION='adult-thyroid-v16'
HORIZON_MS=21600000
PATTERNS=((model.PRIMARY,),(model.CENTRAL,),(model.EXCESS,),(model.ILLNESS,),
          (model.PRIMARY,model.ILLNESS),(model.CENTRAL,model.ILLNESS),(model.EXCESS,model.ILLNESS))

def _draw(seed,key,low,high):
    f=int.from_bytes(hashlib.sha256(f'{VERSION}:{seed}:{key}'.encode('ascii')).digest()[:8],'big')/2**64
    return round(low+(high-low)*f,6)

def profile(seed):
    if type(seed) is not int or not 0<=seed<=2**31-1:raise ValueError('invalid thyroid seed')
    draw=lambda k,a,b:_draw(seed,k,a,b)
    selected=PATTERNS[seed%len(PATTERNS)]
    severity={k:draw('severity:'+k,.17,.94 if len(selected)==1 else .84) for k in selected}
    baseline={k:draw('baseline:'+k,model.VARIABLES[k].minimum,model.VARIABLES[k].maximum) for k in sorted(model.BASELINE_KEYS)}
    v=model.evaluate(severity,baseline).values;low=max(0,-v['metabolic_proxy']);high=max(0,v['metabolic_proxy']);ill=v['illness_drive']
    def symptom(key,prob):return draw(key,0,1)<min(.88,prob)
    def direction(key,negative,positive):
        x=draw(key,0,1);return 'lower' if x<negative else 'higher' if x<negative+positive else 'unchanged'
    q={'baseline':baseline,'progression':{k:draw('progression:'+k,-.012,.025) for k in selected},
       'onset_days':int(draw('onset',8,65.999999)),
       'temperature_preference':direction('temperature_preference',.10+.56*low,.10+.45*high),
       'weight_change':direction('weight_change',.13+.42*high+.16*ill,.10+.36*low),
       'bowel_change':direction('bowel_change',.12+.55*low,.12+.40*high),
       'palpitations':symptom('palpitations',.15+.45*high+.12*ill),
       'concentration':symptom('concentration',.18+.32*low+.22*high+.25*ill),
       'tremor':symptom('tremor',.12+.45*high+.10*ill),
       'sleep_change':symptom('sleep_change',.20+.22*low+.40*high+.13*ill),
       'intercurrent_illness':symptom('intercurrent_illness',.15+.62*ill),
       'observed_tremor':symptom('observed_tremor',.06+.45*high+.07*ill),
       'slowed_responses':symptom('slowed_responses',.08+.32*low+.22*ill)}
    return {'age':int(draw('age',30,68.999999)),'sex':'female' if draw('sex',0,1)<.5 else 'male','variation':int(draw('variation',0,4.999999)),'pathologies':severity,'phenotype':q}

def trajectory(profile,time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1:raise ValueError('invalid thyroid time')
    q=profile['phenotype'];fraction=min(time_ms,HORIZON_MS)/HORIZON_MS
    selected={k:v+fraction*q['progression'][k] for k,v in profile['pathologies'].items()}
    return model.observations(selected,q['baseline'])

def symptom_report(profile):
    q=profile['phenotype']
    return {'presenting':"I've been more tired than usual and not quite myself.", 'fatigue':"I haven't had my usual energy.",
      'onset':f"I've noticed this over roughly {q['onset_days']} days.",
      'temperature_preference':{'lower':"I've been feeling cold more often than usual.",'higher':"I've been feeling hot more easily than usual.",'unchanged':"I haven't noticed a difference in how warm or cold I feel."}[q['temperature_preference']],
      'weight_change':{'lower':"My clothes have felt looser recently.",'higher':"My clothes have felt tighter recently.",'unchanged':"I haven't noticed a clear recent change in weight."}[q['weight_change']],
      'bowel_change':{'lower':"I've been going to the toilet less often and my stools have been harder.",'higher':"I've been opening my bowels more often.",'unchanged':"My bowel habits seem about usual."}[q['bowel_change']],
      'palpitations':"I've sometimes been aware of my heartbeat." if q['palpitations'] else "I haven't noticed my heart pounding or racing.",
      'concentration':"I've been finding it harder to concentrate." if q['concentration'] else "I haven't noticed new difficulty concentrating.",
      'tremor':"My hands have felt shaky occasionally." if q['tremor'] else "I haven't noticed any new shaking of my hands.",
      'sleep_change':"My sleep has been different recently." if q['sleep_change'] else "My sleep seems much as usual.",
      'intercurrent_illness':"I've felt generally ill lately, separate from the tiredness." if q['intercurrent_illness'] else "I haven't noticed a separate recent illness."}
