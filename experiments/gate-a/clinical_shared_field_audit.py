"""Inventory fictional state-field availability for existing panel specifications.

This never turns unmodeled requests into results or treats the presence of a
state field as physiological or clinical validation. No measurement values
are retained in its output.
"""
from __future__ import annotations
from collections import Counter,defaultdict
from pathlib import Path
import argparse,json,math,sys
ROOT=Path(__file__).resolve().parents[2] if Path(__file__).parent.name=='gate-a' else Path.cwd()
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'experiments/gate-a'))
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
from contracts.platform_v1 import canonical_sha256

TIMES=(0,7200000,21600000)


def valid_field(values,key,qualitative):
    row=values.get(key)
    if not isinstance(row,dict) or row.get('status')!='known' or row.get('owner')!=patient.OWNER:return False
    value=row.get('value')
    if qualitative:return row.get('unit') is None and value in patient.CATEGORIES.get(key,())
    return key in patient.UNITS and row.get('unit')==patient.UNITS[key] and type(value) in (int,float) and math.isfinite(value) and value>=0


def audit(version,*,replicates=5,families=None):
    if version not in clinical.SHARED_MENU_PRACTICE_VERSIONS or type(replicates) is not int or not 1<=replicates<=100:
        raise ValueError('invalid shared fictional scope')
    allowed=clinical.practice_families(version);selected=tuple(allowed if families is None else families)
    if not selected or len(set(selected))!=len(selected) or any(f not in allowed for f in selected):raise ValueError('invalid authored family scope')
    states={};menu={};variants=defaultdict(dict)
    for family in selected:
        states[family]=[]
        for seed in range(replicates):
            c=clinical.make_case(seed,family);model=c['clinical_model']
            menu[family]=set(clinical.investigations_for(model))
            for time in TIMES:states[family].append(patient.snapshot(model,'developer-field-audit',c['case_version_id'],time,0)['values'])
        for panel in sorted(menu[family]):
            if not lab.managed(panel,family):continue
            specs=lab.specifications(panel,family)
            qual=lab.URINE_QUALITATIVE if panel=='urinalysis' else ()
            descriptor={'numeric':[list(spec) for spec in specs],'qualitative':[list(spec) for spec in qual]}
            fingerprint=canonical_sha256(descriptor)
            fields=tuple(('state.'+x[0],False) for x in specs)+tuple(('state.'+x[0],True) for x in qual)
            if not fields or len(set(fields))!=len(fields):raise ValueError('invalid authored panel specification')
            if fingerprint not in variants[panel]:variants[panel][fingerprint]={'fields':fields,'families':set()}
            variants[panel][fingerprint]['families'].add(family)
    panels=[]
    for panel,entries in sorted(variants.items()):
        rows=[]
        for fingerprint,desc in sorted(entries.items()):
            fields=desc['fields'];owners=desc['families'];other_spec=0;other_report=0;available=0;incomplete=0;missing=Counter();invalid_managed=0
            for family in selected:
                absent={key for key,qual in fields if any(not valid_field(s,key,qual) for s in states[family])}
                if family in owners:
                    invalid_managed+=bool(absent)
                elif lab.managed(panel,family):other_spec+=1
                elif panel in menu[family]:other_report+=1
                elif absent:
                    incomplete+=1;missing.update(absent)
                else:available+=1
            rows.append({'specification_sha256':fingerprint,'required_numeric_or_qualitative_fields':len(fields),
                         'managed_families':len(owners),'managed_families_with_invalid_fields':invalid_managed,
                         'other_spec_families':other_spec,'already_available_other_report_families':other_report,
                         'unmodeled_families':available+incomplete,'unmodeled_all_fields_available':available,
                         'unmodeled_incomplete_fields':incomplete,'missing_field_family_counts':dict(sorted(missing.items()))})
        panels.append({'panel':panel,'variants':rows})
    return {'schema':'fictional-shared-field-audit/1','version':version,'families':len(selected),
            'snapshots':len(selected)*replicates*len(TIMES),'times_ms':list(TIMES),'panels':panels,
            'automatic_enablement_allowed':False,'limitations':['Presence and basic representation only, never clinically validated relationships or an entitlement to expose a panel.',
             'A field may be inherited, constrained by a simplified authored mechanism, or have different scientific meaning across families.',
             'No numeric results, patient records, diagnosis claims, overrides, or model fitting. New capabilities require versioned model review and independent scientific evidence.']}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',action='append',default=[]);p.add_argument('--replicates',type=int,default=5);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    reports=[audit(v,replicates=a.replicates) for v in a.version or clinical.SHARED_MENU_PRACTICE_VERSIONS]
    with a.output.open('x',encoding='utf-8') as file:json.dump({'reports':reports},file,indent=2);file.write('\n')
    if any(v['managed_families_with_invalid_fields'] for r in reports for panel in r['panels'] for v in panel['variants']):raise SystemExit(1)

if __name__=='__main__':main()
