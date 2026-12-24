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
