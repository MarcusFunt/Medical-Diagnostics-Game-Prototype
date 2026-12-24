import type { Projection } from "./client.mjs";
export interface StudyExportReport {schema:"fictional-clinical-study-export/1";disclaimer:string;encounter:{id:string;case_id:string;revision:number;elapsed_ms:number;submitted_at_ms:number};[key:string]:unknown}
export function studyExport(projection:Projection):StudyExportReport;
export function studyMarkdown(report:StudyExportReport):string;
