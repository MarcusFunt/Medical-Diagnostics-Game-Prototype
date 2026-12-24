type Route={id:string;group:"practice"|"focused";label:string;description:string};
export function groupGenerationRoutes<T extends Route>(routes:T[],query?:string):{mixed:T[];judgment:T[];focused:T[];recommended:string|undefined};
