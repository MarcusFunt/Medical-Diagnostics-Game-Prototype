type Route={id:string;group:"practice"|"focused";label:string;description:string};
export function groupGenerationRoutes<T extends Route>(routes:T[],query?:string):{mixed:T[];judgment:T[];focused:T[];recommended:string|undefined};

export const LIBRARY_BATCH:number;
type CaseMeta={id:string;label:string;complaint:string};
type SessionMeta={playthrough_id:string;case_id:string;status:string;elapsed_ms:number};
export function indexCaseLibrary<C extends CaseMeta,S extends SessionMeta>(state:{clinicalCases?:C[];catalog:string[];sessions:S[]},query?:string,status?:string):{published:{id:string;clinical:C}[];sessions:{session:S;index:number;clinical:C|undefined}[]};
export function libraryWindow<T>(rows:T[],limit?:number):{shown:T[];remaining:number;total:number};
