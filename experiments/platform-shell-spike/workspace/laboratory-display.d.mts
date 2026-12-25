export function valueText(value:number|string,unit:string):string;
export function referenceText(reference:string,unit:string,historical?:boolean):string;
export function referenceIntervalGeometry(measurement:{value:number;unit:string;reference:string},historical?:boolean):{lower:number;upper:number;lowX:number;highX:number;valueX:number;offscale:"below"|"above"|null}|null;
