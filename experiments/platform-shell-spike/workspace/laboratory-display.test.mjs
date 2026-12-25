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
 assert.deepEqual(inRange,{lower:135,upper:145,lowX:30,highX:70,valueX:50,offscale:null});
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
 assert.deepEqual(display.referenceIntervalGeometry({value:Number.MAX_VALUE,unit:"1",reference:"-1-1"}),{lower:-1,upper:1,lowX:30,highX:70,valueX:94,offscale:"above"});
});

test("same reference interval stays fixed across serial results; off-scale is explicit",()=>{
 const plot=value=>display.referenceIntervalGeometry({value,unit:"1",reference:"10-16"});
 const samples=[9.9,10,12,16,16.1,18,30].map(plot);
 for(const row of samples)assert.deepEqual([row.lowX,row.highX],[30,70]);
 assert.ok(samples[0].valueX<30);assert.equal(samples[1].valueX,30);
 assert.equal(plot(13).valueX,50);assert.equal(samples[3].valueX,70);
 assert.ok(samples[4].valueX>70&&samples[4].valueX<samples[5].valueX);
 assert.ok(samples[5].valueX<94);assert.equal(samples[5].offscale,null);
 assert.equal(samples[6].valueX,94);assert.equal(samples[6].offscale,"above");
 assert.equal(plot(5).valueX,6);assert.equal(plot(5).offscale,"below");
 assert.equal(plot(6.4).offscale,null);assert.equal(plot(19.6).offscale,null);
 assert.equal(plot(-Number.MAX_VALUE).offscale,"below");
});
