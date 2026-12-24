"""Pure evidence roles for authored teaching markers, not medical criteria."""
import math

LABEL='Thyroid function panel'
PANEL='thyroid_function'
MEASUREMENTS={'TSH':'mIU/L','Free T4':'pmol/L','Free T3':'pmol/L'}
ORIGIN_ROLES={'primary_like_panel','central_like_panel','excess_like_panel'}
ILLNESS_POSITIVE="I've felt generally ill lately, separate from the tiredness."


def marker_pair(body):
    measurements=body.get('measurements')
    if not isinstance(measurements,list) or len(measurements)!=len(MEASUREMENTS):return None
    values={}
    for item in measurements:
        if not isinstance(item,dict):return None
        name=item.get('name');value=item.get('value')
        if (type(name) is not str or name not in MEASUREMENTS or name in values or item.get('unit')!=MEASUREMENTS[name]
                or type(value) not in (int,float) or not 0<value<=1000 or not math.isfinite(value)):return None
        values[name]=value
    return values


def evidence_roles(items,sex=None):
    roles=set()
    for item in items:
        body=item.get('body')
        if not isinstance(body,dict):continue
        if item.get('kind')=='interview' and isinstance(body.get('answer'),str) and ILLNESS_POSITIVE in body['answer']:
            roles.add('illness_context')
        if item.get('kind')!='investigation' or item.get('label')!=LABEL:continue
        source=item.get('source_ms')
        if type(source) is not int or not 0<=source<=2**31-1:continue
        values=marker_pair(body)
        if values is None:continue
        tsh,ft4,ft3=(values[k] for k in ('TSH','Free T4','Free T3'))
        # Broad authored gates for visibly separated fictional patterns. They are
        # not transferable clinical cutoffs, and no etiologic diagnosis follows.
        if ft4<11.5:
            roles.add('low_ft4_marker')
            if tsh>5.5:roles.add('primary_like_panel')
            if tsh<3.6:roles.add('central_like_panel')
        if ft4>22 or ft3>6.8:
            roles.add('high_hormone_marker')
            if tsh<.35:roles.add('excess_like_panel')
        if ft3<3.25 and ft4>=8 and ft3/ft4<.22 and tsh<4.2:
            roles.add('low_conversion_panel')
    if len(roles&ORIGIN_ROLES)>1:
        roles-=ORIGIN_ROLES;roles.add('discordant_origin_panels')
    return roles
