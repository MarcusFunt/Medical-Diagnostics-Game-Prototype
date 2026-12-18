import test from "node:test";
import assert from "node:assert/strict";
import { Readable } from "node:stream";
import { readBody } from "./server.mjs";

test("HTTP JSON preserves UTF-8 characters split across chunks", async () => {
  const value = { reasoning: "rødgrød 😁 中文" };
  const bytes = Buffer.from(JSON.stringify(value), "utf8");
  const chunks = Array.from(bytes, byte => Buffer.from([byte]));
  assert.deepEqual(await readBody(Readable.from(chunks, { objectMode: false })), value);
});
