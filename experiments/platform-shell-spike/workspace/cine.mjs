// Decode bounded frame-major u16le cine data. Playback never advances Gate A.
const integer = n => Number.isSafeInteger(n) && n >= 0;
const finite = n => typeof n === "number" && Number.isFinite(n);

export async function decodeCine(packet) {
  const m = packet?.manifest, shape = m?.shape, g = m?.cine, c = m?.channels?.[0];
  const base64 = packet?.data_base64;
  if (packet?.encoding !== "u16le-cine-base64" || m?.format !== "u16le-cine" || m.modality !== "echo" ||
      !Array.isArray(shape) || shape.length !== 3 || !shape.every(n => integer(n) && n > 0 && n <= 256) ||
      shape[0] < 2 || !integer(m.byte_length) || m.byte_length > 8_000_000 ||
      shape.reduce((a, b) => a * b, 2) !== m.byte_length ||
      !Array.isArray(m.channels) || m.channels.length !== 1 || c?.unit !== "1" || c.scale !== 1 || c.offset !== 0 ||
      g?.axis_order !== "frame,row,column" || !Array.isArray(g.pixel_spacing_mm) || g.pixel_spacing_mm.length !== 2 ||
      !g.pixel_spacing_mm.every(n => finite(n) && n >= .01 && n <= 100) ||
      !integer(g.start_ms) || !integer(g.frame_interval_ms) || g.frame_interval_ms < 10 || g.frame_interval_ms > 1000 ||
      !integer(m.acquired_at_ms) || g.start_ms + (shape[0] - 1) * g.frame_interval_ms !== m.acquired_at_ms ||
      typeof m.sha256 !== "string" || !/^[a-f0-9]{64}$/.test(m.sha256) ||
      typeof base64 !== "string" || base64.length > Math.ceil(8_000_000 / 3) * 4 ||
      base64.length % 4 !== 0 || !/^[A-Za-z0-9+/]*={0,2}$/.test(base64))
    throw Error("Invalid cine metadata or encoding.");
  const binary = atob(base64);
  if (binary.length !== m.byte_length) throw Error("Cine length does not match.");
  const bytes = Uint8Array.from(binary, ch => ch.charCodeAt(0));
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  if (Array.from(digest, b => b.toString(16).padStart(2, "0")).join("") !== m.sha256)
    throw Error("Cine checksum does not match.");
  return { manifest: m, view: new DataView(bytes.buffer) };
}

export function cineFrame(cine, frame, width, level) {
  const [frames, rows, columns] = cine.manifest.shape;
  if (!integer(frame) || frame >= frames || !finite(width) || width <= 0 || !finite(level))
    throw Error("Invalid cine window or frame.");
  const pixels = new Uint8ClampedArray(rows * columns * 4);
  for (let i = 0; i < rows * columns; i++) {
    const value = cine.view.getUint16((frame * rows * columns + i) * 2, true);
    const gray = Math.max(0, Math.min(255, Math.round((value - level + width / 2) * 255 / width)));
    pixels.set([gray, gray, gray, 255], i * 4);
  }
  return pixels;
}

export function cineDistance(cine, a, b) {
  const [, rows, columns] = cine.manifest.shape;
  if (![a, b].every(p => p && integer(p.row) && p.row < rows && integer(p.column) && p.column < columns))
    throw Error("Invalid cine coordinates.");
  const [dy, dx] = cine.manifest.cine.pixel_spacing_mm;
  return Math.hypot((a.row - b.row) * dy, (a.column - b.column) * dx);
}
