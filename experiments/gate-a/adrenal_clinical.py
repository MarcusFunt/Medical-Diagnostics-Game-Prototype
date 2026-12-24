"""Fictional adrenal-axis assessment rubric, focused on released evidence."""
from __future__ import annotations
import adrenal_pathology as mechanism
from adrenal_evidence import PANELS,evidence_roles

RUBRIC="adult-adrenal-rubric/1"
BROAD="adrenal_axis_marker_unspecified"
SODIUM_BROAD="hypotonic_sodium_imbalance_unspecified"
DIAGNOSES={mechanism.PRIMARY:"Primary-like adrenal hormone-deficit pattern",mechanism.CENTRAL:"Central-like adrenal hormone-deficit pattern",
           mechanism.SOLUTE_LOSS:"Extrarenal solute loss (modeled contributor)",BROAD:"Low basal cortisol marker, cause unspecified",
           SODIUM_BROAD:"Low sodium with reduced effective osmolarity, cause unspecified"}


def diagnoses(model):
    return [k for k in (mechanism.PRIMARY,mechanism.CENTRAL,mechanism.SOLUTE_LOSS) if k in model['pathologies']]


def grade(play,submission,catalog):
    model=play['_private_case']['clinical_model'];truth=set(diagnoses(model))
    selected={submission['leading_diagnosis'],*submission['concurrent_diagnoses']}
    cited=set(submission['cited_evidence_ids']);evidence=play['clinical']['evidence']
    roles=evidence_roles([e for e in evidence if e['id'] in cited])
    low=("low fictional basal cortisol marker",{"low_basal_cortisol_marker"})
    hypo=("low sodium and calculated low effective osmolarity",{"compatible_low_effective_osmolarity"})
    pathways={BROAD:[low],mechanism.PRIMARY:[low,("paired higher ACTH marker",{"primary_like_hormone_pair"})],
        mechanism.CENTRAL:[low,("paired lower ACTH marker",{"central_like_hormone_pair"})],
        SODIUM_BROAD:[hypo],mechanism.SOLUTE_LOSS:[hypo,("paired concentrated urine with lower sodium concentration",{"paired_low_urine_sodium"}),
        ("compatible loss or intake history or dry mucosa",{"loss_history","dry_mucosa"})]}
    supported={d for d,checks in pathways.items() if all(roles&alternatives for _,alternatives in checks)}
    cited_findings=[];missing_findings=[]
    for d in sorted(selected):
        if d not in pathways:
            missing_findings.append(f"{catalog[d]}: no modeled evidence pathway in this case family.");continue
        for description,alternatives in pathways[d]:
            target=cited_findings if roles&alternatives else missing_findings
            target.append(f"{catalog[d]}: {description}.")
    ordered={o['test_id'] for o in play['clinical']['orders'].values()}
    released={o['test_id'] for o in play['clinical']['orders'].values() if o['status']=='released'}
    required=set(PANELS);broad={BROAD,SODIUM_BROAD};specific=selected-broad
    status='correct' if specific==truth else 'partial' if selected&truth or selected&broad else 'incorrect'
    # Broad uncertainty is credited only when actually supported and specific
    # reference pathways have not all been supported by cited evidence.
    if selected&broad and selected<=truth|broad and selected<=supported and not truth<=supported:status='appropriate_uncertainty'
    explanation=[]
    if mechanism.PRIMARY in truth:explanation.append('A primary-like authored deficit reduces glucocorticoid reserve and may also increase the mineralocorticoid-loss proxy; ACTH rises in this pattern.')
    if mechanism.CENTRAL in truth:explanation.append('A central-like authored deficit reduces glucocorticoid reserve without assuming a primary mineralocorticoid-loss mechanism; ACTH is lower in this pattern.')
    if mechanism.SOLUTE_LOSS in truth:explanation.append('Independent extrarenal solute loss contributes to the common solute/water and volume-deficit state.')
    explanation.append('Sodium, urine concentration, potassium and basal hormone markers overlap. Basal cortisol/ACTH are illustrative markers, not stimulation-tested etiology.')
    return {'rubric_version':RUBRIC,'submitted_at_ms':submission['submitted_at_ms'],
        'reference_diagnoses':[d for d in catalog if d in truth],'reference_explanation':explanation,
        'dimensions':{
            'diagnostic_accuracy':{'status':status,'missed':sorted(truth-specific),'outside_reference':sorted(specific-truth)},
            'differential_quality':{'status':'covers_reference' if truth<=set(submission['differential'])|set(submission['concurrent_diagnoses']) else 'partial','ranked':submission['differential']},
            'test_selection':{'status':'core_released' if required<=released else 'incomplete','required':sorted(required),'ordered':sorted(ordered),'released':sorted(released),'missing_released':sorted(required-released)},
            'evidence_binding':{'status':'none_cited' if not cited else 'supported' if selected<=supported else 'partial' if selected&supported else 'insufficient',
                'cited_count':len(cited),'supported_diagnoses':sorted(supported),'missing_diagnoses':sorted(selected-supported),
                'cited_findings':cited_findings,'missing_findings':missing_findings,
                'interpretation':'Fictional compatible marker pathways only, not validated clinical criteria. Missing or unavailable evidence is not a negative finding.'},
            'reasoning':{'status':'recorded_unassessed' if submission.get('reasoning') else 'not_recorded'}},
        'key_evidence':[{'item_id':e['id'],'observation':e['label'],'cited':e['id'] in cited,'supports':e['supports']} for e in evidence],
        'uncertainty':{'scope':'Fictional teaching model; free-text reasoning is not automatically assessed.',
            'cause':'No ACTH stimulation, measured aldosterone/renin, thyroid, autoimmune or pituitary etiology workup. Basal marker gates are authored and not clinical diagnostic thresholds.',
            'interpretation':'No cortisol diurnal model, medication effect, acute crisis progression, neurological risk or treatment modeled.'},
        'sources':[{'title':'Hyponatremia and osmoregulation in adrenal insufficiency','url':'https://pubmed.ncbi.nlm.nih.gov/8263145/'},
                   {'title':'Undiagnosed adrenal insufficiency in euvolaemic hyponatraemia','url':'https://pubmed.ncbi.nlm.nih.gov/27271953/'},
                   {'title':'Adult adrenal insufficiency clinical comparison','url':'https://pubmed.ncbi.nlm.nih.gov/40358484/'},
                   {'title':'Glucocorticoids and potassium handling','url':'https://pubmed.ncbi.nlm.nih.gov/8264146/'},
                   {'title':'Morning cortisol overlap in stimulation-tested cohort','url':'https://pubmed.ncbi.nlm.nih.gov/39848260/'},
                   {'title':'Serum cortisol and sodium in clinical samples','url':'https://pubmed.ncbi.nlm.nih.gov/28856224/'}]}



def _value(values,key):
    import patient_state as patient
    record=values["state."+key]
    if record.get("status")!="known" or record.get("owner")!=patient.OWNER or record.get("unit")!=patient.UNITS["state."+key]:
        raise ValueError("unavailable adrenal observation")
    return record["value"]


def vitals(values):
    return {"temperature_c":_value(values,"temperature"),"respiratory_rate":_value(values,"respiratory_rate"),
            "spo2_percent":_value(values,"oxygen_saturation"),"heart_rate":_value(values,"heart_rate"),
            "blood_pressure":f'{_value(values,"systolic_pressure")}/{_value(values,"diastolic_pressure")}'}


def examine(values,exam_id):
    from water_balance_evidence import DRY,SLOWED
    if exam_id=="general":
        dry=_value(values,"dry_mucosa")=="present";slow=_value(values,"slowed_responses")=="present"
        return {"findings":[DRY if dry else "Mucous membranes do not appear dry.",
                            SLOWED if slow else "No definite slowing of responses observed."],"vitals":vitals(values)},[mechanism.SOLUTE_LOSS] if dry else []
    if exam_id=="abdomen":
        tenderness=_value(values,"abdominal_tenderness")=="present"
        return {"findings":["Mild nonspecific abdominal tenderness." if tenderness else "No definite abdominal tenderness observed."]},[]
    raise ValueError("unavailable adrenal examination")


def report(model,values,panel,annotate,*,measured_body=None):
    import clinical_laboratory as lab
    if panel not in PANELS:raise ValueError("unavailable adrenal investigation")
    body=(lab.measure(values,model["sex"],annotate=annotate,panel=panel,model_version=model["version"]) if measured_body is None else measured_body)
    roles=evidence_roles([{"kind":"investigation","label":PANELS[panel]["label"],"body":body,"source_ms":0}])
    supports=[]
    if "low_basal_cortisol_marker" in roles:supports.append(BROAD)
    if "primary_like_hormone_pair" in roles:supports.append(mechanism.PRIMARY)
    if "central_like_hormone_pair" in roles:supports.append(mechanism.CENTRAL)
    if "compatible_low_effective_osmolarity" in roles:supports.append(SODIUM_BROAD)
    return body,supports
