export const investigations: Record<string, { label: string; kind: string }>;
export function formatTime(ms: number | undefined): string;
export function previewPoints(data: Record<string, unknown>): string | null;
