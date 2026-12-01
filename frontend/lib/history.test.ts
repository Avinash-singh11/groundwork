// Run: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { addTurn, FOLLOW_UP_ANSWER_CHARS, followUpHistory, loadHistory, MAX_TURNS, toSaved, updateTurn } from "./history.ts";
import type { Turn } from "./types.ts";

const turn = (id: string, status: Turn["status"] = "done", askedAt = 1): Turn => ({
  id, question: `q ${id}`, askedAt, status, sources: [], retrieveMs: null, text: "", done: null, error: null,
});
let n = 0;
const newId = () => `c${++n}`;

test("follow-up questions join the same conversation, which moves to the top", () => {
  let { convs, convId } = addTurn([], null, turn("a", "done", 1), newId);
  ({ convs } = addTurn(convs, null, turn("b", "done", 2), newId)); // a second, separate chat
  ({ convs } = addTurn(convs, convId, turn("c", "done", 3), newId)); // follow-up in the first chat
  assert.equal(convs.length, 2);
  assert.equal(convs[0].id, convId);
  assert.deepEqual(convs[0].turns.map((t) => t.id), ["a", "c"]); // oldest first, like a chat
  assert.equal(convs[0].updatedAt, 3);
});

test("a long conversation keeps only the latest questions", () => {
  let convs = addTurn([], null, turn("t0"), newId).convs;
  for (let i = 1; i < MAX_TURNS + 5; i++) convs = addTurn(convs, convs[0].id, turn(`t${i}`), newId).convs;
  assert.equal(convs[0].turns.length, MAX_TURNS);
  assert.equal(convs[0].turns.at(-1)?.id, `t${MAX_TURNS + 4}`);
});

test("updateTurn changes only the matching question", () => {
  const { convs } = addTurn([], null, turn("a", "searching"), newId);
  const next = updateTurn(convs, "a", (t) => ({ ...t, status: "done", text: "hi" }));
  assert.equal(next[0].turns[0].text, "hi");
  assert.equal(convs[0].turns[0].text, ""); // the old state is not mutated (React needs new objects)
});

test("saving drops questions still streaming and conversations left empty", () => {
  let { convs, convId } = addTurn([], null, turn("a", "done"), newId);
  ({ convs } = addTurn(convs, convId, turn("b", "answering"), newId));
  ({ convs } = addTurn(convs, null, turn("c", "searching"), newId));
  const saved = toSaved(convs);
  assert.equal(saved.length, 1);
  assert.deepEqual(saved[0].turns.map((t) => t.id), ["a"]);
});

test("old one-question history (v1) is converted; corrupt history starts empty", () => {
  const v1 = JSON.stringify([turn("x", "done", 5), turn("y", "error", 4)]);
  const convs = loadHistory(null, v1);
  assert.deepEqual(convs.map((c) => [c.turns.length, c.updatedAt]), [[1, 5], [1, 4]]);
  assert.deepEqual(loadHistory("{not json", null), []);
  assert.equal(loadHistory(JSON.stringify(convs), v1).length, 2); // v2 wins when present
});

test("follow-up history: last 3 finished answers only, answers cut to 2,000 characters", () => {
  const t = (id: string, status: Turn["status"], text: string): Turn => ({ ...turn(id, status), text });
  const turns = [t("a", "done", "A"), t("b", "done", "B"), t("c", "error", "half"), t("d", "done", ""),
    t("e", "done", "E".repeat(5000)), t("f", "done", "F")];
  const h = followUpHistory(turns);
  assert.deepEqual(h.map((x) => x.question), ["q b", "q e", "q f"]);
  assert.equal(h[1].answer.length, FOLLOW_UP_ANSWER_CHARS);
  assert.deepEqual(followUpHistory([]), []);
});
