/** Display only: retain exact values and reference text, without adding a unit
 * to prose or interpreting a laboratory result as normal/abnormal. */
const range=/^\s*(?:ULN\s+|[<>≤≥]\s*)?-?\d+(?:\.\d+)?(?:\s*[-–—]\s*-?\d+(?:\.\d+)?)?(?:\s*\(illustrative\))?\s*$/i;
const suffix=unit=>typeof unit==='string'&&unit&&unit!=='1'?' '+unit:'';
export const valueText=(value,unit)=>String(value)+suffix(unit);
export const referenceText=(reference,unit,historical=false)=>String(reference)+(historical||!range.test(String(reference))?'':suffix(unit));
