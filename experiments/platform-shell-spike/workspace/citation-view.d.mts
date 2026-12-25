import type { ClinicalEvidence } from "./client.mjs";
export type CitationFilter="all"|"cited"|"interview"|"examination"|"investigation";
export function citationRows(items:ClinicalEvidence[],cited:readonly string[],filter:CitationFilter,query:string):{item:ClinicalEvidence;index:number}[];

export const MAX_CITATIONS:64;
export function updateCitations(cited:string[],id:string,checked:boolean):string[];

export function updateReleasedCitation(draft:import("./drafts.mjs").Draft,projection:import("./client.mjs").Projection|null,targetId:string,id:string,checked:boolean):import("./drafts.mjs").Draft;
export function pinnedCitationRows(items:ClinicalEvidence[],cited:readonly string[]):ClinicalEvidence[];
