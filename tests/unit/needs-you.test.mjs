// The "Needs you" card: which workspace problems the person must fix.
// Checks needsYou() in lib/dashboard.ts, and that the control page
// (sg_local/static/app.js) lists the same problem codes.
//
//   node --test tests/unit/needs-you.test.mjs
//
// Needs Node 22.18+ (it loads lib/dashboard.ts with built-in type stripping).

import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import assert from "node:assert/strict";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const { needsYou, NEEDS_YOU_CODES } = await import(path.join(ROOT, "lib/dashboard.ts"));

function workspace(overrides = {}) {
  return { team_id: "T1", name: "Acme", status: "active", connected: true, paused: false, last_error: null, ...overrides };
}

const state = (...workspaces) => ({ workspaces });

test("a healthy workspace needs nothing", () => {
  assert.deepEqual(needsYou(state(workspace())), []);
});

test("a signed-out workspace needs you", () => {
  const items = needsYou(state(workspace({ status: "invalid_token", auth: "rejected", connected: false })));
  assert.equal(items.length, 1);
  assert.equal(items[0].info.code, "slack_auth_rejected");
});

test("network trouble does not: Stillgreen keeps trying", () => {
  const offline = workspace({
    status: "error",
    last_error: "network unreachable",
    last_error_info: { code: "network_unreachable", title: "No network", message: "", action: "" },
  });
  assert.deepEqual(needsYou(state(offline)), []);
});

test("a problem only the person can fix does", () => {
  const clock = workspace({
    status: "error",
    last_error: "clock",
    last_error_info: { code: "clock_wrong", title: "Clock is wrong", message: "", action: "" },
  });
  assert.equal(needsYou(state(clock, workspace({ team_id: "T2" }))).length, 1);
});

test("the control page lists the same codes", () => {
  const app = readFileSync(path.join(ROOT, "sg_local/static/app.js"), "utf8");
  const match = app.match(/const NEEDS_YOU_CODES = (\[[^\]]*\]);/);
  assert.ok(match, "NEEDS_YOU_CODES not found in app.js");
  assert.deepEqual(JSON.parse(match[1]), NEEDS_YOU_CODES);
});
