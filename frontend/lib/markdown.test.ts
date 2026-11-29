// Run: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { citedIds, holdBackPartial, parseBlocks, parseInline } from "./markdown.ts";

const A = "dsid_" + "a".repeat(32);
const B = "dsid_" + "b".repeat(32);

test("citations become cite pieces, the space before them is dropped", () => {
  assert.deepEqual(parseInline(`Rollback uses the tool [${A}].`), [
    { kind: "text", text: "Rollback uses the tool" },
    { kind: "cite", ids: [A] },
    { kind: "text", text: "." },
  ]);
});

test("[a, b] and [a][b] both give one group, no repeats", () => {
  assert.deepEqual(parseInline(`x [${A}, ${B}]`)[1], { kind: "cite", ids: [A, B] });
  assert.deepEqual(parseInline(`x [${A}][${B}] [${A}]`)[1], { kind: "cite", ids: [A, B] });
});

test("bold and code; citations inside bold still parse", () => {
  const out = parseInline(`**Owner [${A}]** runs \`deploy\``);
  assert.deepEqual(out[0], { kind: "bold", children: [{ kind: "text", text: "Owner" }, { kind: "cite", ids: [A] }] });
  assert.deepEqual(out[2], { kind: "code", text: "deploy" });
});

test("a half-streamed citation is held back, a finished one is not", () => {
  assert.equal(holdBackPartial(`Done [dsid_aa`), "Done");
  assert.equal(holdBackPartial(`Done [`), "Done");
  assert.equal(holdBackPartial(`Done [${A}`), "Done");
  assert.equal(holdBackPartial(`Done [${A}]`), `Done [${A}]`);
  assert.equal(holdBackPartial("See [note one]"), "See [note one]"); // not a citation
});

test("cited ids in first-cited order", () => {
  assert.deepEqual(citedIds(`x [${B}] y [${A}, ${B}]`), [B, A]);
});

test("blocks: paragraphs, bullet and numbered lists, headings", () => {
  const text = "Intro line\ncontinues.\n\n- one\n- two\n  more\n\n1. first\n2) second\n\n## Notes";
  assert.deepEqual(parseBlocks(text), [
    { kind: "p", text: "Intro line continues." },
    { kind: "ul", items: ["one", "two more"] },
    { kind: "ol", items: ["first", "second"] },
    { kind: "h", text: "Notes" },
  ]);
});
