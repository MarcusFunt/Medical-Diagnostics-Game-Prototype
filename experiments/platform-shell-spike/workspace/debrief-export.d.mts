import type { Projection } from "./client.mjs";
export interface StudySampleEndpoint {evidence_id:string;acquisition_id:string;source_ms:number;value:number}
export interface StudySampleChange {name:string;unit:string;panel:string;method:string;baseline:StudySampleEndpoint;followup:StudySampleEndpoint;elapsed_ms:number;absolute_delta:number;percent_delta:number|null;followup_at_or_beyond_horizon:boolean}
export interface StudyTrajectoryScope {schema:"authored-trajectory-scope/1";horizon_ms:number;submission_at_or_beyond_horizon:boolean}
export interface StudyExportReport {schema:"fictional-clinical-study-export/1";disclaimer:string;encounter:{id:string;case_id:string;revision:number;elapsed_ms:number;submitted_at_ms:number};trajectory_scope?:StudyTrajectoryScope;sample_changes?:StudySampleChange[];[key:string]:unknown}
export function studyExport(projection:Projection):StudyExportReport;
export function studyMarkdown(report:StudyExportReport):string;
