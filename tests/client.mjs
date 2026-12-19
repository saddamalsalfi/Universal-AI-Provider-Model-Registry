import { RegistryClient } from "../sdk/typescript/dist/index.js";
import assert from "node:assert/strict";
const api = new RegistryClient(
  process.env.UAIREG_TEST_URL,
  process.env.UAIREG_TEST_TOKEN,
);
const rows = await api.models("portal", "chat");
assert.equal(rows.length, 1);
assert.equal(rows[0].target_id, process.env.UAIREG_TEST_TARGET);
assert.equal(
  (await api.invoke("portal", "chat", "chat", "ping")).output,
  "Mock: ping",
);
await assert.rejects(
  api.invoke("portal", "system", "chat", "ping", rows[0].target_id),
);
console.log("TypeScript: PASS");
