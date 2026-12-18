export const investigations = {
  A: { label: "Scalar observation", kind: "point" },
  T: { label: "Synthetic signal display", kind: "trace" },
};

export function formatTime(ms) {
  return Number.isFinite(ms) && ms >= 0 ? (ms / 1000).toFixed(1) + " s" : "Unavailable";
}

// The plot is a bounded visual preview of returned samples, with no clinical scale.
export function previewPoints(data) {
  const waveform = data?.display_waveform;
  const lead = waveform?.leads?.II;
  const samples = Array.isArray(lead) ? lead : data?.samples;
  if (!Array.isArray(samples) || samples.length < 2 || samples.length > 10000 ||
      !samples.every(v => Number.isFinite(v) && Math.abs(v) <= 10000)) return null;
  let low = Infinity, high = -Infinity;
  for (const value of samples) { low = Math.min(low, value); high = Math.max(high, value); }
  const range = high - low || 1;
  return samples.map((value, index) =>
    `${(8 + 584 * index / (samples.length - 1)).toFixed(1)},${(112 - 104 * (value - low) / range).toFixed(1)}`).join(" ");
}
