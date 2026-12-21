// Decode only verified, bounded frame-major f32le artifacts. Calibration is
// applied per channel and timestamps use the declared sample clock.
const MAX_BYTES = 8_000_000;
const finite = value => typeof value === "number" && Number.isFinite(value);
const integer = value => Number.isSafeInteger(value) && value >= 0;

export async function decodeWaveform(packet) {
  const m = packet?.manifest, s = m?.sampling, shape = m?.shape, channels = m?.channels;
  if (packet?.encoding !== "f32le-base64" || m?.format !== "f32le" ||
      !Array.isArray(shape) || shape.length !== 2 || !shape.every(n => integer(n) && n > 0) ||
      !Array.isArray(channels) || channels.length !== shape[1] || channels.length > 256 ||
      !integer(m.byte_length) || m.byte_length > MAX_BYTES || shape[0] * shape[1] * 4 !== m.byte_length ||
      !s || !finite(s.sample_rate_hz) || s.sample_rate_hz < 0.001 || s.sample_rate_hz > 1_000_000 ||
      !integer(s.start_ms) || !integer(s.duration_ms) || !s.duration_ms ||
      Math.abs(s.duration_ms * s.sample_rate_hz / 1000 - shape[0]) > 0.000001 ||
      !channels.every(c => c && typeof c.code === "string" && typeof c.label === "string" &&
        typeof c.unit === "string" && c.unit.length > 0 && finite(c.scale) && c.scale !== 0 && finite(c.offset)) ||
      typeof m.sha256 !== "string" || !/^[a-f0-9]{64}$/.test(m.sha256) ||
      typeof packet.data_base64 !== "string" || packet.data_base64.length > Math.ceil(MAX_BYTES / 3) * 4 ||
      !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(packet.data_base64))
    throw Error("Invalid waveform metadata or encoding.");
  if (m.annotations !== undefined && (!Array.isArray(m.annotations) || m.annotations.length > 64 ||
      !m.annotations.every((a, i) => a && integer(a.offset_ms) && a.offset_ms < s.duration_ms &&
        typeof a.label === "string" && a.label.length > 0 && a.label.length <= 80 &&
        (!i || a.offset_ms >= m.annotations[i - 1].offset_ms))))
    throw Error("Invalid waveform markers.");
  const binary = atob(packet.data_base64);
  if (binary.length !== m.byte_length) throw Error("Waveform length does not match.");
  const bytes = Uint8Array.from(binary, c => c.charCodeAt(0));
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  if (Array.from(digest, b => b.toString(16).padStart(2, "0")).join("") !== m.sha256)
    throw Error("Waveform checksum does not match.");
  const view = new DataView(bytes.buffer);
  const bounds = channels.map(() => ({ min: Infinity, max: -Infinity }));
  for (let frame = 0; frame < shape[0]; frame++) for (let channel = 0; channel < shape[1]; channel++) {
    const c = channels[channel], value = view.getFloat32((frame * shape[1] + channel) * 4, true) * c.scale + c.offset;
    if (!finite(value)) throw Error("Waveform contains a nonfinite calibrated sample.");
    bounds[channel].min = Math.min(bounds[channel].min, value);
    bounds[channel].max = Math.max(bounds[channel].max, value);
  }
  return { manifest: m, view, bounds };
}

// A min/max envelope preserves narrow peaks when a trace exceeds the display budget.
export function channelSeries(wave, channel, window = {}) {
  const { manifest: m, view, bounds } = wave;
  if (!integer(channel) || channel >= m.channels.length) throw Error("Unknown waveform channel.");
  const s = m.sampling, stop = s.start_ms + s.duration_ms;
  const startMs = Math.max(s.start_ms, window.startMs ?? s.start_ms);
  const endMs = Math.min(stop, window.endMs ?? stop);
  if (!finite(startMs) || !finite(endMs) || endMs <= startMs) throw Error("Invalid waveform window.");
  const first = Math.max(0, Math.ceil((startMs - s.start_ms) * s.sample_rate_hz / 1000));
  const last = Math.min(m.shape[0], Math.ceil((endMs - s.start_ms) * s.sample_rate_hz / 1000));
  const c = m.channels[channel], points = [];
  function point(i) {
    return { time_ms: s.start_ms + i * 1000 / s.sample_rate_hz,
      value: view.getFloat32((i * m.shape[1] + channel) * 4, true) * c.scale + c.offset };
  }
  if (last - first <= 2000) {
    for (let i = first; i < last; i++) points.push(point(i));
  } else {
    const step = Math.ceil((last - first) / 1000);
    for (let begin = first; begin < last; begin += step) {
      let low = point(begin), high = low;
      for (let i = begin + 1; i < Math.min(last, begin + step); i++) {
        const p = point(i);
        if (p.value < low.value) low = p;
        if (p.value > high.value) high = p;
      }
      if (low.time_ms === high.time_ms) points.push(low);
      else if (low.time_ms < high.time_ms) points.push(low, high);
      else points.push(high, low);
    }
  }
  return { points, startMs, endMs, min: bounds[channel].min, max: bounds[channel].max, label: c.label, unit: c.unit };
}

// Cursor measurements always use original calibrated samples, including when
// the displayed line is an envelope of a longer recording.
export function sampleAt(wave, channel, frame) {
  const { manifest: m, view } = wave;
  if (!integer(channel) || channel >= m.channels.length || !integer(frame) || frame >= m.shape[0])
    throw Error("Invalid waveform sample.");
  const c = m.channels[channel], s = m.sampling;
  return { time_ms: s.start_ms + frame * 1000 / s.sample_rate_hz,
    value: view.getFloat32((frame * m.shape[1] + channel) * 4, true) * c.scale + c.offset };
}

export function sampleWindow(wave, startMs, endMs) {
  const s = wave.manifest.sampling, frames = wave.manifest.shape[0];
  if (!finite(startMs) || !finite(endMs) || endMs <= startMs) throw Error("Invalid sample window.");
  const first = Math.max(0, Math.ceil((startMs - s.start_ms) * s.sample_rate_hz / 1000 - 1e-9));
  const last = Math.min(frames - 1, Math.ceil((endMs - s.start_ms) * s.sample_rate_hz / 1000 - 1e-9) - 1);
  return first <= last ? { first, last } : null;
}

export function measureSamples(wave, channel, a, b) {
  const from = sampleAt(wave, channel, a), to = sampleAt(wave, channel, b);
  return { from, to, deltaMs: to.time_ms - from.time_ms, deltaValue: to.value - from.value };
}

export function sampleStatistics(wave, channel, startMs, endMs) {
  const range = sampleWindow(wave, startMs, endMs);
  if (!range) return null;
  let min = Infinity, max = -Infinity, sum = 0, peakFrame = range.first;
  for (let frame = range.first; frame <= range.last; frame++) {
    const { value } = sampleAt(wave, channel, frame);
    min = Math.min(min, value);
    if (value > max) { max = value; peakFrame = frame; }
    sum += value;
  }
  return { min, max, mean: sum / (range.last - range.first + 1), peakFrame };
}
