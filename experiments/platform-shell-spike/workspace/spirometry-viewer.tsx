import React from "react";
import type { DecodedWaveform } from "./waveform.mjs";

export function SpirometryViewer({ waveform }: { waveform: DecodedWaveform }) {
  const { manifest: m, view } = waveform;
  const volume = m.channels.findIndex(c => c.code === "exhaled-volume" && c.unit === "L");
  const flow = m.channels.findIndex(c => c.code === "expiratory-flow" && c.unit === "L/s");
  if (volume < 0 || flow < 0) return null;
  const [frames, count] = m.shape;
  const value = (frame: number, channel: number) => view.getFloat32((frame * count + channel) * 4, true) *
    m.channels[channel].scale + m.channels[channel].offset;
  const samples = Array.from({ length: frames }, (_, i) => [value(i, volume), value(i, flow)]);
  const xmax = Math.max(1, ...samples.map(p => p[0])), ymax = Math.max(1, ...samples.map(p => p[1]));
  const x = (n: number) => 70 + n / xmax * 610, y = (n: number) => 220 - n / ymax * 195;
  return <section className="work-waveform" aria-label="Flow-volume viewer">
    <h3>Flow-volume curve</h3>
    <p className="work-muted">Synthetic expiration · positive flow · no clinical quality assessment</p>
    <svg viewBox="0 0 720 270" className="work-calibrated-plot" role="img"
      aria-label="Expiratory flow in liters per second against exhaled volume in liters">
      {[0, .25, .5, .75, 1].map(t => <g key={t}>
        <line x1={x(t * xmax)} x2={x(t * xmax)} y1="25" y2="220" className="work-wave-grid" />
        <line x1="70" x2="680" y1={y(t * ymax)} y2={y(t * ymax)} className="work-wave-grid" />
        <text x={x(t * xmax)} y="240" textAnchor="middle">{(t * xmax).toFixed(1)}</text>
        <text x="60" y={y(t * ymax) + 4} textAnchor="end">{(t * ymax).toFixed(1)}</text>
      </g>)}
      <text x="70" y="15">Flow (L/s)</text><text x="375" y="265" textAnchor="middle">Exhaled volume (L)</text>
      <polyline className="work-wave-line" points={samples.map(p => x(p[0]).toFixed(2) + "," + y(p[1]).toFixed(2)).join(" ")} />
    </svg>
  </section>;
}
