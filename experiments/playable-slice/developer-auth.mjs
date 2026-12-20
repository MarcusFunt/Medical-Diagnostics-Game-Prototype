import { createHash, randomBytes, timingSafeEqual } from "node:crypto";

const COOKIE = "medical_game_developer";
const TTL = 30 * 60 * 1000;
const WINDOW = 60 * 1000;
const hash = value => createHash("sha256").update(value, "utf8").digest();

// Local, opt-in authorization. Session credentials never leave HttpOnly cookies.
export class DeveloperAuthorization {
  constructor(token, now = Date.now) {
    this.enabled = typeof token === "string" && token.length >= 32 && token.length <= 256;
    this.tokenHash = this.enabled ? hash(token) : null;
    this.now = now;
    this.sessions = new Map();
    this.attempts = [];
  }
  prune() {
    const now = this.now();
    for (const [id, expires] of this.sessions) if (expires <= now) this.sessions.delete(id);
    this.attempts = this.attempts.filter(t => t > now - WINDOW);
  }
  sessionId(cookie) {
    if (typeof cookie !== "string") return null;
    const matches = cookie.split(";").map(v => v.trim()).filter(v => v.startsWith(COOKIE + "="));
    if (matches.length !== 1) return null;
    const id = matches[0].slice(COOKIE.length + 1);
    return /^[A-Za-z0-9_-]{43}$/.test(id) ? id : null;
  }
  authorized(cookie) {
    this.prune();
    return this.enabled && this.sessions.has(this.sessionId(cookie));
  }
  login(token) {
    this.prune();
    if (!this.enabled) return { status: "disabled" };
    if (this.attempts.length >= 10) return { status: "rate_limited" };
    this.attempts.push(this.now());
    if (typeof token !== "string" || token.length > 256 || !timingSafeEqual(hash(token), this.tokenHash))
      return { status: "forbidden" };
    if (this.sessions.size >= 32) this.sessions.delete(this.sessions.keys().next().value);
    const id = randomBytes(32).toString("base64url");
    this.sessions.set(id, this.now() + TTL);
    return { status: "authorized", cookie: COOKIE + "=" + id +
      "; HttpOnly; SameSite=Strict; Path=/api/developer; Max-Age=" + TTL / 1000 };
  }
  logout(cookie) {
    this.sessions.delete(this.sessionId(cookie));
    return COOKIE + "=; HttpOnly; SameSite=Strict; Path=/api/developer; Max-Age=0";
  }
}
