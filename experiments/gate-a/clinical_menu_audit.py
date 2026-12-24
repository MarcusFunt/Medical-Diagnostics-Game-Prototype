"""Measure pre-order capability-menu leakage using fictional authority projections.

This is not a clinical classification accuracy metric. No history, vitals,
symptoms, evidence, raw identifiers or reference diagnosis are inspected.
"""
from collections import defaultdict
from pathlib import Path
import argparse
import json
import tempfile
from authority import SQLiteAuthority
from port import Actor, Command
import clinical_cases as clinical


def signature(c):
    menu=tuple(x['id'] for x in c['investigations'])
    return menu,(menu,tuple(x['id'] for x in c['exams']),
          tuple((x['label'],x['reason']) for x in c.get('unavailable_modalities',[])),
          tuple(x['id'] for x in c['diagnosis_catalog']))


def audit(version,scratch=None):
    train=defaultdict(set);menus=defaultdict(set);metadata=defaultdict(set);held=[]
    count=0
    for region,span in [('train',range(0,200)),('heldout',range(1000,1300))]:
        for family in clinical.practice_families(version):
            eligible=[s for s in span if clinical.make_practice_case(s,version)['clinical_model']['version']==family][:2]
            if len(eligible)!=2:raise ValueError('missing fictional family in seed span')
            for seed in eligible:
                with tempfile.TemporaryDirectory(dir=scratch,prefix='menu-audit-') as td:
                    authority=SQLiteAuthority(Path(td)/'fixture.sqlite3',player_safe=True);actor=Actor('fictional-menu-audit')
                    result=authority.execute(actor,Command('g','catalog',None,'generate_clinical_case',{'seed':seed,'practice_version':version}))
                    if result.status!='committed':raise RuntimeError('generation failed')
                    started=authority.execute(actor,Command('p','case:'+result.data['case_id'],None,'start_playthrough',{'playthrough_id':'fixture'}))
                    if started.status!='committed':raise RuntimeError('start failed')
                    public=authority.project(actor,'fixture').data['clinical']
                    if public['orders'] or public['evidence']:raise RuntimeError('not an initial encounter')
                    menu,sig=signature(public);menus[menu].add(family);metadata[sig].add(family);count+=1
                    if region=='train':train[sig].add(family)
                    else:held.append((sig,family))
    return {'version':version,'initial_projections':count,'unique_investigation_signatures':len(menus),
            'uniquely_identified_families_by_menu':sum(len(v)==1 for v in menus.values()),
            'unique_all_menu_signatures':len(metadata),'single_family_metadata_signatures':sum(len(v)==1 for v in metadata.values()),
            'heldout_cases':len(held),'heldout_uniquely_identified':sum(train.get(sig)=={family} for sig,family in held),
            'candidate_families_per_signature':sorted([len(v) for v in metadata.values()]),
            'limitation':'Availability may still reveal model scope after an attempted unsupported request; no claim of hidden clinical diagnosis, data security, or predictive validity.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--scratch',type=Path);args=p.parse_args()
    print(json.dumps({'scope':'initial public authority menus only, two training and two held-out seeds per family per protocol',
                      'versions':[audit(v,args.scratch) for v in (clinical.JUDGMENT_PRACTICE_VERSION,clinical.SHARED_PRACTICE_VERSION,clinical.ELEVEN_FAMILY_PRACTICE_VERSION,clinical.THIRTEEN_FAMILY_PRACTICE_VERSION,clinical.OVERLAP_PRACTICE_VERSION)]},indent=2))
