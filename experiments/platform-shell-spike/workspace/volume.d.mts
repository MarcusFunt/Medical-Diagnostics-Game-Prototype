import type { WaveChannel } from "./waveform.mjs";
export interface DecodedVolume {
  manifest: { artifact_id: string; format: string; shape: number[]; channels: WaveChannel[];
    spatial: { axis_order: string; spacing_mm: number[] }; sha256: string };
  view: DataView;
}
export interface Pixel { row: number; column: number }
export function decodeVolume(packet: unknown): Promise<DecodedVolume>;
export function volumeSlice(volume: DecodedVolume, slice: number, width: number, level: number): Uint8ClampedArray<ArrayBuffer>;
export function pixelDistance(volume: DecodedVolume, a: Pixel, b: Pixel): number;
export function volumeRange(volume: DecodedVolume): { min: number; max: number };
