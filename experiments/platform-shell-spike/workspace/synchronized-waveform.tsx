import React from "react";
import { channelSeries } from "./waveform.mjs";
import type { DecodedWaveform } from "./waveform.mjs";

const number = (v: number) => Number(v.toPrecision(5)).toString();

// Every panel uses the same sample clock. Each channel retains its own units.
export function SynchronizedWaveform({ waveform }: { waveform: DecodedWaveform }) {
  const { sampling, channels } = waveform.manifest;
  const start = sampling.start_ms, end = start + sampling.duration_ms;
  return <section aria-label="Synchronized channels" className="work-synchronized">
    <p className="work-muted">Shared sample clock · {sampling.sample_rate_hz} Hz ·
      {" "}{(start / 1000).toFixed(3)}–{(end / 1000).toFixed(3)} s</p>
    {channels.map((channel, index) => {
      const series = channelSeries(waveform, index);
      const margin = Math.max((series.max - series.min) * .06, Math.abs(series.max) * .01, .01);
      const low = series.min - margin, high = series.max + margin;
      const x = (t: number) => 90 + (t - start) / (end - start) * 600;
      const y = (v: number) => 125 - (v - low) / (high - low) * 105;
      const points = series.points.map(p => `${x(p.time_ms).toFixed(2)},${y(p.value).toFixed(2)}`).join(" ");
      return <figure key={channel.code} className="work-wave-channel">
        <figcaption>{channel.label} ({channel.unit})</figcaption>
        <svg viewBox="0 0 720 156" className="work-calibrated-plot" role="img"
          aria-label={`${channel.label}, ${channel.unit}, synchronized time scale`}>
          {[0, .5, 1].map(t => <g key={"y" + t}>
            <line x1="90" x2="690" y1={20 + t * 105} y2={20 + t * 105} className="work-wave-grid" />
            <text x="82" y={24 + t * 105} textAnchor="end">{number(high - t * (high - low))}</text>
          </g>)}
          {[0, .25, .5, .75, 1].map(t => <g key={"x" + t}>
            <line x1={90 + t * 600} x2={90 + t * 600} y1="20" y2="125" className="work-wave-grid" />
            <text x={90 + t * 600} y="145" textAnchor="middle">{((start + t * (end - start)) / 1000).toFixed(2)}</text>
          </g>)}
          <polyline points={points} className="work-wave-line" />
        </svg>
        <small>Time in seconds · range {number(series.min)}–{number(series.max)} {channel.unit}</small>
      </figure>;
    })}
    {channels.some(c => c.code === "heart-rhythm") && <details><summary>Pulse rhythm codes</summary>
      <p>0 Normal sinus · 1 Sinus bradycardia · 2 Sinus tachycardia · 3 Sinus PEA · 4 Asystole ·
        {" "}5 Coarse VF · 6 Fine VF · 7 Pulseless VT · 8 Stable VT · 9 Unstable VT</p>
      <p className="work-muted">Codes are discrete model states. The ECG and pressure are sampled at the same native ticks.</p>
    </details>}
  </section>;
}
