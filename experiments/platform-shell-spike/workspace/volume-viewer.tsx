import React, { useEffect, useMemo, useRef, useState } from "react";
import { pixelDistance, volumeSlice, volumeRange } from "./volume.mjs";
import type { DecodedVolume, Pixel } from "./volume.mjs";

export function VolumeViewer({ volume }: { volume: DecodedVolume }) {
  const [slices, rows, columns] = volume.manifest.shape;
  const [slice, setSlice] = useState(Math.floor(slices / 2));
  const bounds = useMemo(() => volumeRange(volume), [volume]);
  const [width, setWidth] = useState(Math.max(1, bounds.max - bounds.min));
  const [level, setLevel] = useState((bounds.min + bounds.max) / 2), [zoom, setZoom] = useState(4);
  const [a, setA] = useState<Pixel | null>(null), [b, setB] = useState<Pixel | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    if (ctx) ctx.putImageData(new ImageData(volumeSlice(volume, slice, width, level), columns, rows), 0, 0);
  }, [volume, slice, width, level, rows, columns]);
  const choose = (point: Pixel) => { if (!a || b) { setA(point); setB(null); } else setB(point); };
  const changeSlice = (n: number) => { setSlice(n); setA(null); setB(null); };
  const distance = a && b ? pixelDistance(volume, a, b) : null;
  return <section className="work-waveform" aria-label="Image stack viewer">
    <h3>Image stack</h3>
    <p className="work-muted">{slices} slices · spacing {volume.manifest.spatial.spacing_mm.join(" × ")} mm
      (slice, row, column) · verified checksum</p>
    <div className="work-wave-controls">
      <label>Slice {slice + 1} of {slices}<input aria-label="Slice" type="range" min="0" max={slices - 1}
        value={slice} onChange={e => changeSlice(Number(e.target.value))} /></label>
      <label>Window width<input type="range" min="1" max="65535" value={width}
        onChange={e => setWidth(Number(e.target.value))} /></label>
      <label>Window level<input type="range" min="0" max="65535" value={level}
        onChange={e => setLevel(Number(e.target.value))} /></label>
      <label>Zoom<select value={zoom} onChange={e => setZoom(Number(e.target.value))}>
        {[1, 2, 4, 6, 8].map(n => <option key={n} value={n}>{n}×</option>)}</select></label>
    </div>
    <div className="work-volume-frame"><canvas ref={canvas} width={columns} height={rows}
      role="img" aria-label={"Image slice " + (slice + 1)}
      style={{ width: columns * zoom, height: rows * zoom, imageRendering: "pixelated" }}
      onClick={e => {
        const rect = e.currentTarget.getBoundingClientRect();
        const column = Math.floor((e.clientX - rect.left) / rect.width * columns);
        const row = Math.floor((e.clientY - rect.top) / rect.height * rows);
        if (column >= 0 && column < columns && row >= 0 && row < rows) choose({ row, column });
      }} /></div>
    <p>Click two pixels to measure within the slice, or enter coordinates below.</p>
    {[["A", a, setA], ["B", b, setB]].map(([label, point, setter]) => {
      const current = point as Pixel | null, update = setter as (p: Pixel | null) => void;
      return <fieldset key={label as string} className="work-pixel-input"><legend>Point {label as string}</legend>
        <label>Row<input type="number" min="0" max={rows - 1} value={current?.row ?? ""}
          onChange={e => { const n = Number(e.target.value); if (e.target.value !== "" && Number.isInteger(n) && n >= 0 && n < rows)
            update({ row: n, column: current?.column ?? 0 }); }} /></label>
        <label>Column<input type="number" min="0" max={columns - 1} value={current?.column ?? ""}
          onChange={e => { const n = Number(e.target.value); if (e.target.value !== "" && Number.isInteger(n) && n >= 0 && n < columns)
            update({ row: current?.row ?? 0, column: n }); }} /></label></fieldset>;
    })}
    <p role="status">{distance === null ? "Choose two points." : "Distance " + distance.toFixed(2) + " mm"}</p>
    <button className="work-secondary" onClick={() => { setA(null); setB(null); }}>Clear measurement</button>
  </section>;
}
