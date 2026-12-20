// Host-controlled boundary for the four pinned MIT signal modules.
// stdout contains one JSON header line followed by frame-major f32le bytes.
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const vm = require("node:vm");

const root = path.resolve(__dirname, "../../../third_party/12-lead-generator");
const manifest = JSON.parse(fs.readFileSync(path.join(root, "source-manifest.json"), "utf8"));
const pin = "0db754d5a30e826d7662d1ba76961e088a315a91";
if (manifest.commit !== pin) throw Error("Unexpected generator revision");
const leads = ["I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"];
const input = JSON.parse(fs.readFileSync(0, "utf8"));
if (Object.keys(input).sort().join(",") !== "rate,seed" ||
    !Number.isInteger(input.seed) || input.seed < 0 || input.seed > 2147483647 ||
    !Number.isInteger(input.rate) || input.rate < 40 || input.rate > 180)
  throw Error("Invalid engineering parameters");
const window = {};
const context = vm.createContext({ window, Float32Array, Float64Array, Array, Math });
for (const name of ["leads.js", "morphology.js", "rhythm.js", "generator.js"]) {
  const source = fs.readFileSync(path.join(root, name), "utf8").replace(/\r\n/g, "\n");
  if (crypto.createHash("sha256").update(source).digest("hex") !== manifest.files[name])
    throw Error("Generator source checksum mismatch");
  vm.runInContext(source, context, { filename: name, timeout: 5000 });
}
// Upstream treats zero as a missing seed. Map it explicitly to one.
const result = window.EKG.generator.generate({
  rhythm: "sinus", rate: input.rate, seed: input.seed || 1, noise: 0.012, artifact: "none"
});
if (result.fs !== 500 || result.duration !== 10 || result.leadNames.join(",") !== leads.join(","))
  throw Error("Unexpected generator dimensions");
const bytes = Buffer.alloc(5000 * leads.length * 4);
for (let channel = 0; channel < leads.length; channel++) {
  const values = result.leads[leads[channel]];
  if (values.length !== 5000) throw Error("Unexpected lead length");
  for (let frame = 0; frame < 5000; frame++) {
    if (!Number.isFinite(values[frame])) throw Error("Nonfinite generator output");
    bytes.writeFloatLE(values[frame], (frame * leads.length + channel) * 4);
  }
}
process.stdout.write(JSON.stringify({
  schema: "lead-generator/1", revision: pin, sample_rate_hz: 500, frames: 5000, leads, unit: "mV"
}) + "\n");
process.stdout.write(bytes);
