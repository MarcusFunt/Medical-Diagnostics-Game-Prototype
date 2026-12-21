// A bounded, single-channel u16le volume in slice/row/column order.
const integer = n => Number.isSafeInteger(n) && n > 0;
const finite = n => typeof n === "number" && Number.isFinite(n);

export async function decodeVolume(packet) {
  const m = packet?.manifest, shape = m?.shape, geometry = m?.spatial, channel = m?.channels?.[0];
  if (packet?.encoding !== "u16le-base64" || m?.format !== "u16le-volume" || m.modality !== "image" ||
      !Array.isArray(shape) || shape.length !== 3 || !shape.every(n => integer(n) && n <= 256) ||
      !integer(m.byte_length) || m.byte_length > 8_000_000 ||
      shape.reduce((a, b) => a * b, 2) !== m.byte_length ||
      !Array.isArray(m.channels) || m.channels.length !== 1 || channel?.unit !== "1" ||
      channel.scale !== 1 || channel.offset !== 0 || geometry?.axis_order !== "slice,row,column" ||
      !Array.isArray(geometry.spacing_mm) || geometry.spacing_mm.length !== 3 ||
      !geometry.spacing_mm.every(n => finite(n) && n >= .01 && n <= 100) ||
      !/^[a-f0-9]{64}$/.test(m.sha256 || "") ||
      typeof packet.data_base64 !== "string" || packet.data_base64.length > Math.ceil(8_000_000 / 3) * 4 ||
      !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(packet.data_base64))
    throw Error("Invalid image stack metadata or encoding.");
  const binary = atob(packet.data_base64);
  if (binary.length !== m.byte_length) throw Error("Image stack length does not match.");
  const bytes = Uint8Array.from(binary, c => c.charCodeAt(0));
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  if (Array.from(digest, b => b.toString(16).padStart(2, "0")).join("") !== m.sha256)
    throw Error("Image stack checksum does not match.");
  return { manifest: m, view: new DataView(bytes.buffer) };
}

export function volumeSlice(volume, slice, width, level) {
  const [slices, rows, columns] = volume.manifest.shape;
  if (!Number.isInteger(slice) || slice < 0 || slice >= slices || !finite(width) || width <= 0 || !finite(level))
    throw Error("Invalid image window or slice.");
  const pixels = new Uint8ClampedArray(rows * columns * 4);
  for (let i = 0; i < rows * columns; i++) {
    const value = volume.view.getUint16((slice * rows * columns + i) * 2, true);
    const gray = Math.max(0, Math.min(255, Math.round((value - level + width / 2) * 255 / width)));
    pixels.set([gray, gray, gray, 255], i * 4);
  }
  return pixels;
}

export function pixelDistance(volume, a, b) {
  const [, rows, columns] = volume.manifest.shape;
  if (![a, b].every(p => p && Number.isInteger(p.row) && p.row >= 0 && p.row < rows &&
      Number.isInteger(p.column) && p.column >= 0 && p.column < columns))
    throw Error("Invalid image coordinates.");
  const [, dy, dx] = volume.manifest.spatial.spacing_mm;
  return Math.hypot((a.row - b.row) * dy, (a.column - b.column) * dx);
}

export function volumeRange(volume) {
  const count = volume.manifest.byte_length / 2;
  let min = Infinity, max = -Infinity;
  for (let i = 0; i < count; i++) {
    const value = volume.view.getUint16(i * 2, true);
    min = Math.min(min, value); max = Math.max(max, value);
  }
  return { min, max };
}
