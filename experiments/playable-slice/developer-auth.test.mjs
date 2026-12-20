import test from "node:test";
import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { DeveloperAuthorization } from "./developer-auth.mjs";

test("developer access is opt-in and sessions expire and revoke", () => {
  let now = 100;
  assert.equal(new DeveloperAuthorization("").login("anything").status, "disabled");
  const token = randomBytes(32).toString("hex");
  const auth = new DeveloperAuthorization(token, () => now);
  assert.equal(auth.login("incorrect").status, "forbidden");
  const login = auth.login(token);
  assert.equal(login.status, "authorized");
  assert.match(login.cookie, /HttpOnly; SameSite=Strict; Path=\/api\/developer/);
  const cookie = login.cookie.split(";")[0];
  assert.equal(auth.authorized(cookie), true);
  assert.equal(auth.authorized(cookie + "; " + cookie), false);
  auth.logout(cookie);
  assert.equal(auth.authorized(cookie), false);
  const later = auth.login(token).cookie.split(";")[0];
  now += 30 * 60 * 1000;
  assert.equal(auth.authorized(later), false);
});

test("failed login attempts are bounded", () => {
  let now = 0;
  const auth = new DeveloperAuthorization("x".repeat(32), () => now);
  for (let i = 0; i < 10; i++) assert.equal(auth.login("bad").status, "forbidden");
  assert.equal(auth.login("x".repeat(32)).status, "rate_limited");
  now += 60000;
  assert.equal(auth.login("x".repeat(32)).status, "authorized");
});
