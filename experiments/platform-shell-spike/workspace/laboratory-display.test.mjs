import test from "node:test";
import assert from "node:assert/strict";
import * as display from "./laboratory-display.mjs";
test("numeric intervals and upper limits retain units without inventing validation",()=>{
 assert.equal(display.referenceText("135–145 (illustrative)","mmol/L"),"135–145 (illustrative) mmol/L");
 assert.equal(display.referenceText("ULN 40 (illustrative)","U/L"),"ULN 40 (illustrative) U/L");
 assert.equal(display.referenceText("5–10 U/L","U/L"),"5–10 U/L");
});
test("prose, formulae and historical record context are not unit-bearing numeric ranges",()=>{
 assert.equal(display.referenceText("Context-dependent illustrative marker","pmol/L"),"Context-dependent illustrative marker");
 assert.equal(display.referenceText("2*Na + glucose + urea","mOsm/L"),"2*Na + glucose + urea");
 assert.equal(display.referenceText("42 days ago","umol/L",true),"42 days ago");
});
test("dimensionless quantities display without a spurious trailing one",()=>{
 assert.equal(display.valueText(7.39,"1"),"7.39");assert.equal(display.referenceText("7.35–7.45","1"),"7.35–7.45");assert.equal(display.valueText(98,"%"),"98 %");
});

test("numeric interval visualization uses exact reported bounds and value, not a medical classification",()=>{
 const inRange=display.referenceIntervalGeometry({value:140,unit:"mmol/L",reference:"135-145 (illustrative)"});
 assert.deepEqual(inRange,{lower:135,upper:145,lowX:6,highX:94,valueX:50});
 const below=display.referenceIntervalGeometry({value:120,unit:"mmol/L",reference:"135–145"});
 assert.ok(below.valueX<below.lowX&&below.lowX<below.highX);
 const above=display.referenceIntervalGeometry({value:180,unit:"mmol/L",reference:"135—145"});
 assert.ok(above.lowX<above.highX&&above.highX<above.valueX);
 assert.equal(display.referenceIntervalGeometry({value:-2,unit:"1",reference:"-3--1"}).valueX,50);
});
test("interval visualization refuses ambiguous, historical, nonfinite and unscaled input",()=>{
 for(const reference of ["Context dependent","ULN 40 (illustrative)","< 40","5-5","7-3","5-10 U/L","2*Na + glucose + urea","1e2-2e2",null]){
  assert.equal(display.referenceIntervalGeometry({value:6,unit:"U/L",reference}),null);
 }
 for(const value of ["6",NaN,Infinity,-Infinity])assert.equal(display.referenceIntervalGeometry({value,unit:"U/L",reference:"5-10"}),null);
 assert.equal(display.referenceIntervalGeometry({value:6,unit:"",reference:"5-10"}),null);
 assert.equal(display.referenceIntervalGeometry({value:6,unit:"U/L",reference:"5-10"},true),null);
 assert.equal(display.referenceIntervalGeometry({value:Number.MAX_VALUE,unit:"1",reference:"-1-1"})?.valueX,94);
});
