import React, { useEffect, useRef, useState } from "react";
import { cineDistance, cineFrame } from "./cine.mjs";
import type { DecodedCine } from "./cine.mjs";
import type { Pixel } from "./volume.mjs";

export function CineViewer({ cine }: { cine: DecodedCine }) {
  const [frames, rows, columns] = cine.manifest.shape;
  const geometry = cine.manifest.cine;
  const [frame, setFrame] = useState(0), [playing, setPlaying] = useState(false);
  const [width, setWidth] = useState(3000), [level, setLevel] = useState(1500), [zoom, setZoom] = useState(4);
  const [a, setA] = useState<Pixel | null>(null), [b, setB] = useState<Pixel | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    if (ctx) ctx.putImageData(new ImageData(cineFrame(cine, frame, width, level), columns, rows), 0, 0);
  }, [cine, frame, width, level, rows, columns]);
  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => setFrame(i => (i + 1) % frames), geometry.frame_interval_ms);
    return () => window.clearInterval(timer);
  }, [playing, frames, geometry.frame_interval_ms]);
  const clear = () => { setA(null); setB(null); };
  const choose = (point: Pixel) => { if (!a || b) { setA(point); setB(null); } else setB(point); };
  const distance = a && b ? cineDistance(cine, a, b) : null;
  return <section className="work-waveform" aria-label="Cine viewer">
    <h3>Synthetic ultrasound cine</h3>
    <p className="work-muted">{frames} frames · {geometry.frame_interval_ms} ms/frame · pixel spacing
      {" "}{geometry.pixel_spacing_mm.join(" × ")} mm · verified checksum</p>
    <div className="work-wave-controls">
      <button className="work-secondary" onClick={() => { clear(); setPlaying(!playing); }}>
        {playing ? "Pause cine" : "Play cine"}</button>
      <label>Frame {frame + 1} of {frames}<input aria-label="Cine frame" type="range" min="0" max={frames - 1}
        value={frame} onChange={e => { setPlaying(false); clear(); setFrame(Number(e.target.value)); }} /></label>
      <label>Window width<input type="range" min="1" max="65535" value={width} onChange={e => setWidth(Number(e.target.value))} /></label>
      <label>Window level<input type="range" min="0" max="65535" value={level} onChange={e => setLevel(Number(e.target.value))} /></label>
      <label>Zoom<select value={zoom} onChange={e => setZoom(Number(e.target.value))}>
        {[1, 2, 4, 6, 8].map(n => <option key={n} value={n}>{n}×</option>)}</select></label>
    </div>
    <p>Source time {(geometry.start_ms + frame * geometry.frame_interval_ms) / 1000} s</p>
    <div className="work-volume-frame"><canvas ref={canvas} width={columns} height={rows} role="img"
      aria-label={"Synthetic ultrasound frame " + (frame + 1)}
      style={{ width: columns * zoom, height: rows * zoom, imageRendering: "pixelated" }}
      onClick={e => {
        if (playing) return;
        const rect = e.currentTarget.getBoundingClientRect();
        const column = Math.floor((e.clientX - rect.left) / rect.width * columns);
        const row = Math.floor((e.clientY - rect.top) / rect.height * rows);
        if (column >= 0 && column < columns && row >= 0 && row < rows) choose({ row, column });
      }} /></div>
    <p>Pause playback to measure. Click two pixels or enter their coordinates.</p>
    {([["A", a, setA], ["B", b, setB]] as const).map(([label, point, update]) =>
      <fieldset key={label} className="work-pixel-input" disabled={playing}><legend>Point {label}</legend>
        <label>Row<input type="number" min="0" max={rows - 1} value={point?.row ?? ""}
          onChange={e => { const n = Number(e.target.value); if (e.target.value !== "" && Number.isInteger(n) && n >= 0 && n < rows)
            update({ row: n, column: point?.column ?? 0 }); }} /></label>
        <label>Column<input type="number" min="0" max={columns - 1} value={point?.column ?? ""}
          onChange={e => { const n = Number(e.target.value); if (e.target.value !== "" && Number.isInteger(n) && n >= 0 && n < columns)
            update({ row: point?.row ?? 0, column: n }); }} /></label>
      </fieldset>)}
    <p role="status">{distance === null ? "Choose two points." : "Distance " + distance.toFixed(2) + " mm"}</p>
    <button className="work-secondary" onClick={clear}>Clear measurement</button>
  </section>;
}
