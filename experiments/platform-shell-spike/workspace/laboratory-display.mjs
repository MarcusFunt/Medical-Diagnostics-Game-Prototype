/** Display only: retain exact values and reference text, without adding a unit
 * to prose or interpreting a laboratory result as normal/abnormal. */
const range=/^\s*(?:ULN\s+|[<>≤≥]\s*)?-?\d+(?:\.\d+)?(?:\s*[-–—]\s*-?\d+(?:\.\d+)?)?(?:\s*\(illustrative\))?\s*$/i;
const suffix=unit=>typeof unit==='string'&&unit&&unit!=='1'?' '+unit:'';
export const valueText=(value,unit)=>String(value)+suffix(unit);
export const referenceText=(reference,unit,historical=false)=>String(reference)+(historical||!range.test(String(reference))?'':suffix(unit));

// Plot only a literal two-sided numeric interval supplied alongside this
// exact result. Historical text, formulae and context-dependent bounds do not
// become ranges. The plot is descriptive; it makes no clinical classification.
const twoSided=/^\s*(-?\d+(?:\.\d+)?)\s*[-\u2013\u2014]\s*(-?\d+(?:\.\d+)?)\s*(?:\(illustrative\))?\s*$/i;
export function referenceIntervalGeometry(measurement,historical=false){
  if(historical||!measurement||typeof measurement.reference!=="string"||
    typeof measurement.unit!=="string"||!measurement.unit.trim()||!Number.isFinite(measurement.value))return null;
  const match=twoSided.exec(measurement.reference);
  if(!match)return null;
  const lower=Number(match[1]),upper=Number(match[2]),value=measurement.value;
  if(!Number.isFinite(lower)||!Number.isFinite(upper)||lower>=upper)return null;
  const min=Math.min(lower,value),max=Math.max(upper,value),span=max-min;
  if(!Number.isFinite(span)||span<=0)return null;
  // Normalize before scaling to avoid overflows for extreme numeric values.
  const x=v=>Math.max(6,Math.min(94,6+88*((v-min)/span)));
  const lowX=x(lower),highX=x(upper),valueX=x(value);
  return [lowX,highX,valueX].every(Number.isFinite)?{lower,upper,lowX,highX,valueX}:null;
}
