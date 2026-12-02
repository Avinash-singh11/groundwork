// Run: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { layoutWaterfall, slowestLeaf, stepLabel } from "./trace.ts";
import type { TraceStep } from "./types.ts";

const s = (name: string, start_ms: number, ms: number | null, depth = 1): TraceStep => ({ name, type: "span", depth, start_ms, ms });

test("bars are placed by start time and sized by duration on one scale", () => {
  const { rows, scaleMs } = layoutWaterfall([s("retrieve-documents", 0, 100), s("generate-answer", 100, 300)]);
  assert.equal(scaleMs, 400);
  assert.deepEqual(rows.map((r) => [r.left, r.width]), [[0, 25], [25, 75]]);
  assert.equal(rows[1].label, "Write the answer");
});

test("the request's total time widens the scale; tiny steps stay visible", () => {
  const { rows, scaleMs } = layoutWaterfall([s("fuse-rrf", 10, 0.1)], 1000);
  assert.equal(scaleMs, 1000);
  assert.equal(rows[0].width, 0.6);
});

test("a step without a duration runs to the end of the scale", () => {
  const { rows } = layoutWaterfall([s("a", 0, 50), s("b", 50, null)]);
  assert.equal(rows[1].running, true);
  assert.equal(rows[1].left + rows[1].width, 100);
});

test("empty steps do not divide by zero", () => {
  const { rows, scaleMs } = layoutWaterfall([]);
  assert.equal(rows.length, 0);
  assert.equal(scaleMs, 1);
});

test("unknown step names become readable", () => {
  assert.equal(stepLabel("plan-searches"), "Plan searches");
  assert.equal(stepLabel("search-bm25"), "Keyword search (BM25)");
});

test("slowest leaf ignores parent steps that only contain children", () => {
  const steps = [s("retrieve-documents", 0, 500), s("search-bm25", 0, 400, 2), s("generate-answer", 500, 300)];
  assert.equal(slowestLeaf(steps)?.name, "search-bm25");
});
