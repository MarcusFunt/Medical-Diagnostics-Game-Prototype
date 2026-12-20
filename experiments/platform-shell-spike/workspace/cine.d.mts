import type { WaveChannel } from "./waveform.mjs";
import type { Pixel } from "./volume.mjs";
export interface DecodedCine {
  manifest: { artifact_id: string; format: string; shape: number[]; channels: WaveChannel[];
    cine: { axis_order: string; pixel_spacing_mm: number[]; start_ms: number; frame_interval_ms: number };
    acquired_at_ms: number; sha256: string };
  view: DataView;
}
export function decodeCine(packet: unknown): Promise<DecodedCine>;
export function cineFrame(cine: DecodedCine, frame: number, width: number, level: number): Uint8ClampedArray<ArrayBuffer>;
export function cineDistance(cine: DecodedCine, a: Pixel, b: Pixel): number;
