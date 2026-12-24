"""Reusable, version-pinned marker rubric for new fictional case families.

This component grades recorded observations and separately compares the authored
reference. It does not interpret real patient data or automatically grade prose.
Legacy family rubrics remain untouched so old encounter debriefs stay readable.
"""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

@dataclass(frozen=True)
class MarkerRubric:
    version:str
    pathways:Mapping
    broad:frozenset[str]
    required:frozenset[str]

    def __post_init__(self):
        if not isinstance(self.version,str) or not self.version or not isinstance(self.pathways,Mapping) or not self.pathways or not self.required:
            raise ValueError('invalid marker rubric')
        normalized={}
        for diagnosis,checks in self.pathways.items():
            if not isinstance(diagnosis,str) or not diagnosis or not checks:raise ValueError('invalid marker pathway')
            result=[]
            for name,alternatives in checks:
                if not isinstance(name,str) or not name or not isinstance(alternatives,frozenset) or not alternatives or any(not isinstance(x,str) or not x for x in alternatives):
                    raise ValueError('invalid marker requirement')
                result.append((name,alternatives))
            normalized[diagnosis]=tuple(result)
        if not self.broad<=set(normalized) or any(not isinstance(x,str) or not x for x in self.required):raise ValueError('invalid rubric scope')
        object.__setattr__(self,'pathways',MappingProxyType(normalized))

    def grade(self,play,submission,catalog,truth,role_extractor,explanation,uncertainty,sources):
        selected={submission['leading_diagnosis'],*submission['concurrent_diagnoses']}
        if not truth or not truth<=set(self.pathways)-self.broad or not selected<=set(catalog) or not set(self.pathways)<=set(catalog):raise ValueError('incompatible marker rubric or catalog')
        cited=set(submission['cited_evidence_ids']);evidence=play['clinical']['evidence']
        roles=role_extractor([e for e in evidence if e['id'] in cited])
        supported={d for d,checks in self.pathways.items() if all(roles&alternatives for _,alternatives in checks)}
        specific=selected-self.broad
        if selected==truth:status='correct'
        elif selected&self.broad and selected<=truth|self.broad and selected<=supported and not truth<=supported:status='appropriate_uncertainty'
        elif selected&truth or selected&self.broad&supported:status='partial'
        else:status='incorrect'
        good=[];missing=[]
        for d in sorted(selected):
            if d not in self.pathways:
                missing.append(f'{catalog[d]}: no modeled evidence pathway in this case family.');continue
            for name,alternatives in self.pathways[d]:
                (good if roles&alternatives else missing).append(f'{catalog[d]}: {name}.')
        orders=list(play['clinical']['orders'].values())
        ordered={o['test_id'] for o in orders};released={o['test_id'] for o in orders if o['status']=='released'}
        return {'rubric_version':self.version,'submitted_at_ms':submission['submitted_at_ms'],
          'reference_diagnoses':[d for d in catalog if d in truth],'reference_explanation':list(explanation),
          'dimensions':{
            'diagnostic_accuracy':{'status':status,'missed':sorted(truth-specific),'outside_reference':sorted(specific-truth)},
            'differential_quality':{'status':'covers_reference' if truth<=set(submission['differential'])|set(submission['concurrent_diagnoses']) else 'partial','ranked':submission['differential']},
            'test_selection':{'status':'core_released' if self.required<=released else 'incomplete','required':sorted(self.required),'ordered':sorted(ordered),'released':sorted(released),'missing_released':sorted(self.required-released)},
            'evidence_binding':{'status':'none_cited' if not cited else 'supported' if selected<=supported else 'partial' if selected&supported else 'insufficient',
              'cited_count':len(cited),'supported_diagnoses':sorted(supported),'missing_diagnoses':sorted(selected-supported),'cited_findings':good,'missing_findings':missing,
              'interpretation':'Fictional compatible observation pathways only; missing or unavailable evidence is not a negative result.'},
            'reasoning':{'status':'recorded_unassessed' if submission.get('reasoning') else 'not_recorded'}},
          'key_evidence':[{'item_id':e['id'],'observation':e['label'],'cited':e['id'] in cited,'supports':e['supports']} for e in evidence],
          'uncertainty':dict(uncertainty),'sources':list(sources)}
