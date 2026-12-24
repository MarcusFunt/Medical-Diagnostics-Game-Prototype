"""Render an offline, aggregate-only fictional population audit as HTML.

The chart is a visualization of authored distributions, not clinical
validation, prevalence, diagnostic calibration or an individual case export.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from html import escape
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2] if Path(__file__).parent.name=="gate-a" else Path.cwd()
sys.path.insert(0,str(ROOT))
from contracts.platform_v1 import canonical_sha256

SCHEMA="fictional-population-audit/1"
ORDER=("min","p05","p25","median","p75","p95","max")
def text(value):return escape(str(value),quote=True)
def number(v):return type(v) in (float,int) and -1e6<=v<=1e6 and math.isfinite(v)
def fmt(v):return format(v,".6g") if number(v) else "unavailable"

def _validated(report):
    if not isinstance(report,dict) or report.get("schema")!=SCHEMA:
        raise ValueError("unsupported population audit")
    body={k:v for k,v in report.items() if k!="aggregate_sha256"}
    if report.get("aggregate_sha256")!=canonical_sha256(body):
        raise ValueError("population audit checksum mismatch")
    if (not isinstance(report.get("versions"),list) or not report["versions"]
            or type(report.get("seed_count")) is not int or report["seed_count"]<1
            or not isinstance(report.get("times_ms"),list) or not report["times_ms"]
            or any(type(t) is not int or t<0 for t in report["times_ms"])):
        raise ValueError("invalid population audit scope")
    for version in report["versions"]:
        if (not isinstance(version,dict) or not isinstance(version.get("version"),str)
                or type(version.get("cases")) is not int or version["cases"]<0
                or not isinstance(version.get("groups"),list)
                or not isinstance(version.get("panel_capture_counts"),list)
                or any(not isinstance(row,dict) or type(row.get("n")) is not int or row["n"]<0
                       for row in version["panel_capture_counts"])):
            raise ValueError("invalid version aggregate shape")
    return report

def measurement_groups(version,time_ms):
    groups=defaultdict(list)
    for group in version["groups"]:
        components=tuple(group["reference_components"])
        for stat in group["measurements"]:
            if stat["source"]!="managed_acquisition" or stat["time_ms"]!=time_ms:
                continue
            if (type(stat.get("n")) is not int or stat["n"]<1 or
                not all(number(stat.get(x)) for x in ORDER) or
                [stat[x] for x in ORDER]!=sorted(stat[x] for x in ORDER)):
                raise ValueError("invalid aggregate statistic")
            key=(group["model_version"],*(stat[x] for x in ("panel","method","name","unit")))
            groups[key].append((components,stat))
    for rows in groups.values():
        if len(set(c for c,_ in rows))!=len(rows):
            raise ValueError("duplicate exact simulation group")
    return dict(sorted(groups.items()))

def bar(stat,lo,hi):
    def x(v):return 150.0 if hi==lo else 8+284*(v-lo)/(hi-lo)
    x0,x1,x2,mid,x3,x4,x5=(x(stat[k]) for k in ORDER)
    caption=f"n={stat['n']}, min {fmt(stat['min'])}, p25 {fmt(stat['p25'])}, median {fmt(stat['median'])}, p75 {fmt(stat['p75'])}, max {fmt(stat['max'])}"
    return (f'<svg class="range" viewBox="0 0 300 30" role="img" aria-label="{text(caption)}">'
            f'<title>{text(caption)}</title><line x1="{x0:.2f}" x2="{x5:.2f}" y1="15" y2="15" stroke="#9eacb4" stroke-width="2"/>'
            f'<line x1="{x1:.2f}" x2="{x4:.2f}" y1="15" y2="15" stroke="#4e8d95" stroke-width="5"/>'
            f'<rect x="{x2:.2f}" y="7" width="{max(.7,x3-x2):.2f}" height="16" rx="2" fill="#287c86"/>'
            f'<line x1="{mid:.2f}" x2="{mid:.2f}" y1="4" y2="26" stroke="#b53e2b" stroke-width="2.5"/>'
            '</svg>')

def render(report,time_ms=None):
    report=_validated(report)
    time_ms=report["times_ms"][0] if time_ms is None else time_ms
    if type(time_ms) is not int or time_ms not in report["times_ms"]:
        raise ValueError("selected time not in audit")
    title="Fictional population audit"
    header="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fictional population audit</title><style>
:root{font:15px/1.5 system-ui,sans-serif;color:#17323c;background:#edf2f4;--line:#c6d5da}
body{margin:0}main{max-width:1180px;margin:auto;padding:clamp(1rem,3vw,2.4rem)}
header{padding:1rem 0}h1{font-size:clamp(1.7rem,4vw,2.7rem);margin:.1rem 0}
h2,h3,p{margin:.4rem 0}h3{font-size:1.04rem}small,.muted{color:#4a626c}
section,details.version{background:white;border:1px solid var(--line);border-radius:.7rem;padding:1rem;margin:.75rem 0}
summary{cursor:pointer;font-weight:650}summary:focus-visible{outline:2px solid #006bc4}
code{overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;margin:.5rem 0;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:.45rem;border-bottom:1px solid var(--line);vertical-align:middle}
thead th{background:#e8f4f3}td:first-child{max-width:25rem;overflow-wrap:anywhere}
.scroll{overflow-x:auto}.range{width:230px;max-width:100%;min-width:170px;height:26px}
.tag{background:#eaf7f4;color:#195b4d;padding:.15rem .4rem;border-radius:.3rem}
.warning{color:#875222}.metric{border-top:1px solid var(--line);padding:.6rem 0}
nav a{color:#006a70;margin-right:.8rem}footer{color:#4a626c;padding:1rem 0}
@media(max-width:600px){
 .metric table,.metric tbody{display:block;width:100%}
 .metric thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
 .metric tbody tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.15rem .4rem;border-bottom:1px solid var(--line);padding:.35rem 0}
 .metric tbody th,.metric tbody td{border:0;padding:.28rem .3rem;overflow-wrap:anywhere;min-width:0}
 .metric tbody th[scope="row"],.metric tbody td:nth-of-type(2){grid-column:1/-1}
 .metric tbody td:nth-of-type(1)::before{content:"n: ";font-weight:650}
 .metric tbody td:nth-of-type(3)::before{content:"Median: ";font-weight:650}
 .metric tbody td:nth-of-type(4)::before{content:"IQR: ";font-weight:650}
 .metric tbody td:nth-of-type(5)::before{content:"Range: ";font-weight:650}
 .metric .range{width:100%;min-width:0;max-width:100%;height:auto}
}
</style><main>"""
    pieces=[header,f"<header><h1>{title}</h1><p>Authored simulation measurements, not clinical validation. No individual patient records.</p>",
        f"<p>Audit fingerprint: <code>{text(report['aggregate_sha256'])}</code></p>",
        f"<p>Seed count per requested version: {text(report['seed_count'])}; displayed collection time: {time_ms/3600000:.3g} h.</p></header>",
        '<section><h2>Coverage</h2><div class="scroll"><table><thead><tr><th>Version</th><th>Cases</th><th>Groups</th><th>Panel observations (all times)</th><th>Constant measurements (all times)</th></tr></thead><tbody>']
    for i,version in enumerate(report["versions"]):
        groups=version["groups"]
        captures=sum(row["n"] for row in version["panel_capture_counts"])
        constants=sum(len(group["constant_measurements"]) if "constant_measurements" in group else
                      sum(stat["n"]>=3 and stat["min"]==stat["max"] for stat in group["measurements"])
                      for group in groups)
        pieces.append(f'<tr><th scope="row"><a href="#version-{i}">{text(version["version"])}</a></th><td>{text(version["cases"])}</td><td>{len(groups)}</td><td>{captures}</td><td>{constants}</td></tr>')
    pieces.append('</tbody></table></div><p class="muted">Constant values are review hints, not automatically defects. All-time capture counts include written/artifact context, not verification of native waveform payloads.</p></section>')
    pieces.append('<section><h2>How to read the distributions</h2><p>Thin line: observed min–max; thick line: 5th–95th percentiles; teal box: interquartile range; red line: median. Every row shares the exact model, panel, method, collection time, and unit axis for that metric. Ranges depend on authored samples and cannot establish diagnostic performance.</p></section>')
    for i,version in enumerate(report["versions"]):
        grouped=measurement_groups(version,time_ms)
        pieces.append(f'<details class="version" id="version-{i}"><summary>{text(version["version"])} · {len(grouped)} managed measurement distributions</summary>')
        for (model,panel,method,name,unit),rows in grouped.items():
            lo=min(stat["min"] for _,stat in rows);hi=max(stat["max"] for _,stat in rows)
            pieces.append(f'<div class="metric"><h3>{text(name)} <span class="tag">{text(unit)}</span></h3><small>{text(model)} · {text(panel)} · {text(method)} · shared axis {fmt(lo)}–{fmt(hi)} {text(unit)}</small>')
            pieces.append('<div class="scroll"><table><thead><tr><th>Reference components</th><th>n</th><th>Distribution</th><th>Median</th><th>p25–p75</th><th>Min–max</th></tr></thead><tbody>')
            for component,stat in rows:
                hint=' <small class="warning">constant</small>' if stat["n"]>=3 and stat["min"]==stat["max"] else ''
                pieces.append(f'<tr><th scope="row">{text(", ".join(component))}{hint}</th><td>{stat["n"]}</td><td>{bar(stat,lo,hi)}</td><td>{fmt(stat["median"])}</td><td>{fmt(stat["p25"])}–{fmt(stat["p75"])}</td><td>{fmt(stat["min"])}–{fmt(stat["max"])}</td></tr>')
            pieces.append('</tbody></table></div></div>')
        if not grouped:pieces.append('<p>No managed numeric acquisitions at this audit time.</p>')
        pieces.append('</details>')
    pieces.append('<footer>Offline developer report. Compare empirically sourced summaries only after reviewing the population, timing, method, unit and mapping. No automatic calibration.</footer></main></html>')
    return "\n".join(pieces)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit",required=True,type=Path)
    parser.add_argument("--time-ms",type=int)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    with args.audit.open(encoding="utf-8") as file:report=json.load(file)
    content=render(report,args.time_ms)
    with args.output.open("x",encoding="utf-8") as file:file.write(content)
if __name__=="__main__":main()
