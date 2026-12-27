import test from "node:test";
import assert from "node:assert/strict";
import * as clock from "./clinical-timeline.mjs";
const o=(id,status,release)=>({order_id:id,status,ordered_at_ms:0,release_at_ms:release});
test("jump to earliest valid pending release without including canceled or completed orders",()=>{
 assert.equal(typeof clock.nextRelease,"function");
 const orders=[o("a","cancelled",600000),o("b","processing",900000),o("c","ordered",1800000),o("d","released",500000)];
 assert.deepEqual(clock.nextRelease(orders,300000),{atMs:900000,durationMs:600000,count:1});
 assert.deepEqual(clock.nextRelease([...orders,o("e","ordered",900000)],300000),{atMs:900000,durationMs:600000,count:2});
 assert.equal(clock.nextRelease([o("a","cancelled",600000)],300000),null);
});
test("malformed, duplicate, overdue, zero and beyond-clock dates cannot drive a wait",()=>{
 assert.equal(clock.nextRelease([o("a","processing",300000),o("b","ordered",2**31),o("c","processing",NaN),o("d","ordered",900000),o("d","ordered",1000000)],300000),null);
 assert.equal(clock.nextRelease([o("a","ordered",900000)],Number.NaN),null);
});

test("fictional trajectory notice begins at the six-hour authored boundary",()=>{
 assert.equal(clock.FICTIONAL_TRAJECTORY_HORIZON_MS,21600000);
 assert.equal(clock.trajectoryAtHorizon(21599999),false);
 assert.equal(clock.trajectoryAtHorizon(21600000),true);
 assert.equal(clock.trajectoryAtHorizon(43200000),true);
 assert.equal(clock.trajectoryAtHorizon(NaN),false);
});
