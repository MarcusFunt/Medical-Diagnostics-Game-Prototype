import type { ClinicalEvidence } from "./client.mjs";
export type CitationFilter="all"|"cited"|"interview"|"examination"|"investigation";
export function citationRows(items:ClinicalEvidence[],cited:readonly string[],filter:CitationFilter,query:string):{item:ClinicalEvidence;index:number}[];

export const MAX_CITATIONS:64;
export function updateCitations(cited:string[],id:string,checked:boolean):string[];
