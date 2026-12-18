// Run only against the reviewed, isolated upstream checkout.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const pin = '0db754d5a30e826d7662d1ba76961e088a315a91';
const root = path.resolve(process.argv[2] || '');
assert.ok(process.argv[2], 'Pass the isolated clone path');
assert.equal(execFileSync('git', ['-C', root, 'rev-parse', 'HEAD'], {encoding:'utf8'}).trim(), pin);
assert.equal(execFileSync('git', ['-C', root, 'status', '--porcelain'], {encoding:'utf8'}).trim(), '');
const window = {};
const context = vm.createContext({window, Float32Array, Float64Array, Array, Math, console});
for (const name of ['leads.js', 'morphology.js', 'rhythm.js', 'generator.js']) {
  vm.runInContext(fs.readFileSync(path.join(root, 'assets', 'js', name), 'utf8'), context, {filename:name});
}
function inspect(config) {
  const output = window.EKG.generator.generate(config);
  const leads = ['I','II','III','aVR','aVL','aVF','V1','V2','V3','V4','V5','V6'];
  assert.deepEqual(Array.from(output.leadNames), leads);
  assert.equal(output.fs, 500);
  assert.equal(output.duration, 10);
  const hash = crypto.createHash('sha256');
  let peak = 0;
  for (const lead of leads) {
    const samples = output.leads[lead];
    assert.equal(samples.length, 5000);
    const bytes = Buffer.alloc(samples.length * 4);
    for (let i=0; i<samples.length; i++) {
      assert.ok(Number.isFinite(samples[i]));
      peak = Math.max(peak, Math.abs(samples[i]));
      bytes.writeFloatLE(samples[i], i * 4);
    }
    hash.update(bytes);
  }
  return {sha256:hash.digest('hex'), sample_rate_hz:output.fs, frames:5000, leads, peak,
          beats:output.measurements.beatCount, reported_hr:output.measurements.hr};
}
const sinus = inspect({rhythm:'sinus', rate:75, seed:7});
const repeat = inspect({rhythm:'sinus', rate:75, seed:7});
const other = inspect({rhythm:'sinus', rate:75, seed:8});
const afib = inspect({rhythm:'afib', rate:110, seed:7});
assert.equal(sinus.sha256, repeat.sha256);
assert.notEqual(sinus.sha256, other.sha256);
assert.notEqual(sinus.sha256, afib.sha256);
console.log(JSON.stringify({pin, sinus, repeat, other, afib, scope:'engineering smoke only'}, null, 2));
