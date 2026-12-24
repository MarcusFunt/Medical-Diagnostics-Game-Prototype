export interface InvestigationChoice {id:string;label:string;}
export function investigationGroups(menu:unknown):{id:string;label:string;count:number}[];
export function filterInvestigations(menu:unknown,query?:string,group?:string):InvestigationChoice[];
