import React, { useMemo, useState } from "react";
import { channelSeries } from "./waveform.mjs";
import type { DecodedWaveform } from "./waveform.mjs";

const number = (value: number) => Number(value.toPrecision(5)).toString();
const seconds = (ms: number) => (ms / 1000).toFixed(3);

export function WaveformViewer({ waveform }: { waveform: DecodedWaveform }) {
  const [channel, setChannel] = useState(0);
  const [fraction, setFraction] = useState(1);
  const [position, setPosition] = useState(0);
  const manifest = waveform.manifest, sampling = manifest.sampling;
  const duration = sampling.duration_ms * fraction;
  const start = sampling.start_ms + (sampling.duration_ms - duration) * position;
  const series = useMemo(() => channelSeries(waveform, channel, { startMs: start, endMs: start + duration }),
    [waveform, channel, start, duration]);
  const padding = series.max === series.min ? Math.max(Math.abs(series.max) * 0.1, 1) : (series.max - series.min) * 0.05;
  const low = series.min - padding, high = series.max + padding;
  const left = 95, right = 695, top = 20, bottom = 225;
  const x = (ms: number) => left + (ms - series.startMs) / (series.endMs - series.startMs) * (right - left);
  const y = (value: number) => bottom - (value - low) / (high - low) * (bottom - top);
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const points = series.points.map(p => `${x(p.time_ms).toFixed(2)},${y(p.value).toFixed(2)}`).join(" ");
  return <section className="work-waveform" aria-label="Calibrated waveform viewer">
    <h3>Calibrated waveform</h3>
    <p className="work-muted">Fictional engineering signal · {number(sampling.sample_rate_hz)} Hz · verified checksum</p>
    <div className="work-wave-controls">
      <label>Waveform channel<select value={channel} onChange={event => setChannel(Number(event.target.value))}>
        {manifest.channels.map((c, i) => <option key={c.code} value={i}>{c.label} ({c.unit})</option>)}
      </select></label>
      <label>Time window<select value={fraction} onChange={event => { setFraction(Number(event.target.value)); setPosition(0); }}>
        <option value={1}>Full recording</option><option value={0.5}>Half recording</option>
        <option value={0.25}>Quarter recording</option>
      </select></label>
      {fraction < 1 && <label>Window position<input type="range" min="0" max="1" step="0.05"
        value={position} onChange={event => setPosition(Number(event.target.value))} /></label>}
    </div>
    <svg viewBox="0 0 720 280" className="work-calibrated-plot" role="img"
      aria-label={`${series.label}, ${series.unit}, ${seconds(series.startMs)} to ${seconds(series.endMs)} seconds`}>
      {ticks.map(t => {
        const yy = top + t * (bottom - top), value = high - t * (high - low);
        return <g key={"y" + t}><line x1={left} x2={right} y1={yy} y2={yy} className="work-wave-grid" />
          <text x={left - 8} y={yy + 4} textAnchor="end">{number(value)}</text></g>;
      })}
      {ticks.map(t => {
        const xx = left + t * (right - left), ms = series.startMs + t * (series.endMs - series.startMs);
        return <g key={"x" + t}><line x1={xx} x2={xx} y1={top} y2={bottom} className="work-wave-grid" />
          <text x={xx} y={bottom + 18} textAnchor="middle">{seconds(ms)}</text></g>;
      })}
      {manifest.annotations?.map((marker, index) => {
        const time = sampling.start_ms + marker.offset_ms;
        return time >= series.startMs && time < series.endMs &&
          <line key={index} x1={x(time)} x2={x(time)} y1={top} y2={bottom} stroke="currentColor" strokeDasharray="4 4" />;
      })}
      <text x={left} y="12">{series.unit}</text>
      <text x={(left + right) / 2} y="270" textAnchor="middle">Time (s)</text>
      <polyline points={points} className="work-wave-line" />
    </svg>
    <p>Window {seconds(series.startMs)}–{seconds(series.endMs)} s. Channel range
      {" "}{number(series.min)} to {number(series.max)} {series.unit}.</p>
    {!!manifest.annotations?.length && <ul aria-label="Recording event markers">
      {manifest.annotations.map((marker, i) => <li key={i}>{seconds(sampling.start_ms + marker.offset_ms)} s · {marker.label}</li>)}
    </ul>}
    <details><summary>Sample values</summary>
      <p className="work-muted">First {Math.min(12, series.points.length)} displayed points in this window.</p>
      <table className="work-wave-table"><thead><tr><th>Time (s)</th><th>Value ({series.unit})</th></tr></thead>
        <tbody>{series.points.slice(0, 12).map(p => <tr key={p.time_ms}>
          <td>{seconds(p.time_ms)}</td><td>{number(p.value)}</td></tr>)}</tbody>
      </table>
    </details>
  </section>;
}
