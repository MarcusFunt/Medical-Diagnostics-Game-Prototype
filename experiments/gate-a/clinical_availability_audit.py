"""Developer-only audit of authority menu availability, not medical observations or diagnostic accuracy."""
from __future__ import annotations
from collections import defaultdict
from itertools import islice
from pathlib import Path
import argparse
import json
import tempfile
import sys
ROOT=Path(__file__).resolve().parents[2] if Path(__file__).parent.name=="gate-a" else Path.cwd()
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/"experiments/gate-a"))
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
from clinical_menu_audit import signature


def summarize(training,heldout):
    training=list(training);heldout=list(heldout)
    width=len(training[0][1]) if training else 0
    if not width or any(not isinstance(family,str) or len(vector)!=width or any(v not in ('ok','no') for v in vector) for family,vector in training+heldout):
        raise ValueError('invalid status-pattern rows')
    vectors=defaultdict(set)
    for family,vector in training:vectors[tuple(vector)].add(family)
    per_column=[]
    for i in range(width):
        statuses=defaultdict(set)
        for family,vector in training:statuses[vector[i]].add(family)
        per_column.append(sum(len(x)==1 for x in statuses.values()))
    exact=wrong=unseen=multi=0
    for family,vector in heldout:
        group=vectors.get(tuple(vector),set())
        if not group:unseen+=1
        elif group=={family}:exact+=1
        elif len(group)==1:wrong+=1
        else:multi+=1
    return {'distinct_training_status_vectors':len(vectors),
            'training_vectors_single_family':sum(len(f)==1 for f in vectors.values()),
            'heldout_exact_single_family_matches':exact,'heldout_unique_wrong_family':wrong,
            'heldout_unseen_vectors':unseen,'heldout_multi_family_vectors':multi,
            'maximum_single_request_unique_families':max(per_column),
            'requests_with_single_family_response':sum(x>0 for x in per_column)}


def audit(version,*,seeds_per_family=2,families=None,scratch=None):
    if version not in clinical.SHARED_MENU_PRACTICE_VERSIONS or type(seeds_per_family) is not int or not 1<=seeds_per_family<=5:
        raise ValueError('audit requires an explicit shared-menu practice and bounded repetition')
    allowed=clinical.practice_families(version)
    selected=tuple(allowed if families is None else families)
    if not selected or len(set(selected))!=len(selected) or any(f not in allowed for f in selected):raise ValueError('invalid authored family scope')
    train=[];held=[];signatures=set();layout=None;unsupported=0;unsupported_mutations=0;committed=0
    for target,span in ((train,range(500)),(held,range(1000,2000))):
        for family in selected:
            eligible=list(islice((n for n in span if clinical.make_practice_case(n,version)['clinical_model']['version']==family),seeds_per_family))
            if len(eligible)!=seeds_per_family:raise ValueError('insufficient representative fictional encounters')
            for choice in eligible:
                with tempfile.TemporaryDirectory(dir=scratch,prefix='availability-audit-') as td:
                    authority=SQLiteAuthority(Path(td)/'fixture.sqlite3',player_safe=True);actor=Actor('fictional-availability-review')
                    gen=authority.execute(actor,Command('g','catalog',None,'generate_clinical_case',{'seed':choice,'practice_version':version}))
                    if gen.status!='committed':raise RuntimeError('generation failed')
                    start=authority.execute(actor,Command('p','case:'+gen.data['case_id'],None,'start_playthrough',{'playthrough_id':'fixture'}))
                    if start.status!='committed':raise RuntimeError('start failed')
                    before=authority.project(actor,'fixture');c=before.data['clinical']
                    if c['orders'] or c['evidence']:raise RuntimeError('expected initial public menu')
                    signatures.add(signature(c)[1])
                    actions=tuple(('order_clinical_investigation','test_id',x['id']) for x in c['investigations'])+tuple(('clinical_examine','exam_id',x['id']) for x in c['exams'])
                    if layout is None:layout=actions
                    elif actions!=layout:raise RuntimeError('shared public menu unexpectedly changed')
                    response=[]
                    for i,(command,field,identity) in enumerate(actions):
                        current=authority.project(actor,'fixture')
                        receipt=authority.execute(actor,Command(f'probe-{i}','fixture',current.revision,command,{field:identity}))
                        after=authority.project(actor,'fixture')
                        if receipt.status=='not_modeled':
                            unsupported+=1;response.append('no')
                            if after!=current:unsupported_mutations+=1
                        elif receipt.status=='committed':
                            committed+=1;response.append('ok')
                            if after.revision!=current.revision+1:raise RuntimeError('committed request revision mismatch')
                        else:raise RuntimeError('unexpected request response: '+receipt.status)
                    target.append((family,tuple(response)))
    return {'schema':'fictional-availability-audit/1','version':version,'families':len(selected),
            'training_cases':len(train),'heldout_cases':len(held),'initial_menu_signatures':len(signatures),
            'requests_per_case':len(layout),'supported_requests':committed,'unsupported_requests':unsupported,
            'unsupported_mutations':unsupported_mutations,**summarize(train,held),
            'limitations':['Only statuses of fictional requests; no symptoms, values, reference diagnoses or patient records inspected.',
                           'Known authored family scope can be exposed by request availability; this is not clinical accuracy or a diagnostic shortcut.',
                           'Unmodeled requests must not be changed into fictitious normal reports.']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',action='append',default=[]);parser.add_argument('--replicates',type=int,default=2)
    parser.add_argument('--scratch',type=Path);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    reports=[audit(v,seeds_per_family=args.replicates,scratch=args.scratch) for v in args.version or clinical.SHARED_MENU_PRACTICE_VERSIONS]
    with args.output.open('x',encoding='utf-8') as file:json.dump({'reports':reports},file,indent=2);file.write('\n')
    if any(r['unsupported_mutations'] for r in reports):raise SystemExit(1)

if __name__=='__main__':main()
