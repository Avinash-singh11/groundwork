// Run: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { answerBody } from "./evidence.ts";

const A = "dsid_" + "a".repeat(32);

test("cuts the evidence block off", () => {
  const text = `Priya owns it [${A}].\n\nEVIDENCE:\n[${A}] "Rollback owner for perf-canary: Priya Shah"`;
  assert.equal(answerBody(text), `Priya owns it [${A}].`);
});

test("accepts markdown forms of the marker", () => {
  assert.equal(answerBody("Answer.\n**Evidence:**\n- quote"), "Answer.");
  assert.equal(answerBody("Answer.\n## Evidence\n- quote"), "Answer.");
});

test("an answer without a block is unchanged", () => {
  const text = "The evidence shows Priya owns it.\n";
  assert.equal(answerBody(text), text);
  assert.equal(answerBody(text, true), text);
});

test("while streaming, a half-arrived marker is hidden", () => {
  assert.equal(answerBody("Priya owns it.\n\nEVID", true), "Priya owns it.");
  assert.equal(answerBody("Priya owns it.\n\n**Evi", true), "Priya owns it.");
  assert.equal(answerBody("Priya owns it.\n\nEVID", false), "Priya owns it.\n\nEVID");
  assert.equal(answerBody("Priya owns it.\nThe", true), "Priya owns it.\nThe");
});
