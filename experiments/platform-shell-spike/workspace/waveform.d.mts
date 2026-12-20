export interface WaveChannel { code: string; label: string; unit: string; scale: number; offset: number }
export interface WaveManifest {
  artifact_id: string; format: string; shape: number[]; byte_length: number; sha256: string;
  modality?: string; annotations?: { offset_ms: number; label: string }[];
  sampling: { sample_rate_hz: number; start_ms: number; duration_ms: number }; channels: WaveChannel[];
}
export interface DecodedWaveform {
  manifest: WaveManifest; view: DataView; bounds: { min: number; max: number }[];
}
export function decodeWaveform(packet: unknown): Promise<DecodedWaveform>;
export function channelSeries(wave: DecodedWaveform, channel: number,
  window?: { startMs?: number; endMs?: number }): {
    points: { time_ms: number; value: number }[]; startMs: number; endMs: number;
    min: number; max: number; label: string; unit: string;
  };
