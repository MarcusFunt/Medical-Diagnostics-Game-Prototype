export interface TimelineEntry { id:string; kind:"release"|"collection"|"chart_review"|"capture"|"order"|"cancellation"|"examination"|"interview"; atMs:number; label:string; evidenceId?:string; status?:string; expectedAtMs?:number; preview?:string; historicalDaysBefore?:number; historical?:boolean; }
export function timelineEntries(clinical:unknown,elapsedMs:number):TimelineEntry[];
export function timelineFilter(rows:TimelineEntry[],category:string):TimelineEntry[];

export function nextRelease(orders:unknown,elapsedMs:number):{atMs:number;durationMs:number;count:number}|null;

export const FICTIONAL_TRAJECTORY_HORIZON_MS: number;
export function trajectoryAtHorizon(elapsedMs: number): boolean;
