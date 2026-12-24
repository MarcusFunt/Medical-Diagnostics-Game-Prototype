export interface TimelineEntry { id:string; kind:"release"|"collection"|"chart_review"|"order"|"cancellation"|"examination"|"interview"; atMs:number; label:string; evidenceId?:string; status?:string; expectedAtMs?:number; preview?:string; historicalDaysBefore?:number; historical?:boolean; }
export function timelineEntries(clinical:unknown,elapsedMs:number):TimelineEntry[];
export function timelineFilter(rows:TimelineEntry[],category:string):TimelineEntry[];
