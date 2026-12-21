import React, { useEffect, useRef, useState } from "react";
import type { Projection } from "./client.mjs";
import type { DecodedWaveform } from "./waveform.mjs";
import { SynchronizedWaveform } from "./synchronized-waveform";

export function PulseMonitorPreview({ projection, load }: {
  projection: Projection; load: (p: Projection) => Promise<DecodedWaveform>;
}) {
  const [wave, setWave] = useState<DecodedWaveform | null>(null);
  const [status, setStatus] = useState("");
  const generation = useRef(0);
  useEffect(() => {
    generation.current++;
    setWave(null); setStatus("");
    return () => { generation.current++; };
  }, [projection.target_id, projection.revision]);
  async function preview() {
    const current = ++generation.current;
    setStatus("Loading native Pulse preview…"); setWave(null);
    try {
      const result = await load(projection);
      if (current !== generation.current) return;
      setWave(result); setStatus("");
    } catch {
      if (current === generation.current) setStatus("Native Pulse preview is unavailable.");
    }
  }
  if (!projection.data.pulse_investigations?.available || projection.status !== "active") return null;
  return <section aria-label="Synchronized Pulse monitor">
    <h3>Synchronized Pulse monitor</h3>
    <p className="work-muted">Preview four seconds from the committed checkpoint. Pressure, heart rate,
      rhythm and model-generated lead III share the native 20 ms clock. ECG detail is limited to 50 Hz.
      {" "}Order the synchronized recording to retain and cite evidence.</p>
    <button className="work-secondary" disabled={!!status.startsWith("Loading")} onClick={() => void preview()}>
      {wave ? "Refresh native preview" : "Preview native cardiovascular signals"}</button>
    {status && <p role="status">{status}</p>}
    {wave && <SynchronizedWaveform waveform={wave} />}
  </section>;
}
