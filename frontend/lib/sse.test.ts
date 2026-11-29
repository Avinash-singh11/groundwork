// Run: npm test   (Node's built-in test runner; Node 24 runs TypeScript files directly)
import assert from "node:assert/strict";
import { test } from "node:test";
import { SSEParser } from "./sse.ts";

test("one event per blank line, data parsed as given", () => {
  const p = new SSEParser();
  const out = p.feed('event: token\ndata: {"text": "Hi"}\n\nevent: done\ndata: {}\n\n');
  assert.deepEqual(out, [
    { event: "token", data: '{"text": "Hi"}' },
    { event: "done", data: "{}" },
  ]);
});

test("an event split across chunks, even mid-line, is assembled", () => {
  const p = new SSEParser();
  assert.deepEqual(p.feed("event: tok"), []);
  assert.deepEqual(p.feed('en\ndata: {"te'), []);
  assert.deepEqual(p.feed('xt": "a"}\n'), []);
  assert.deepEqual(p.feed("\n"), [{ event: "token", data: '{"text": "a"}' }]);
});

test("CRLF line endings, including a CR split from its LF", () => {
  const p = new SSEParser();
  assert.deepEqual(p.feed("event: x\r\ndata: 1\r"), []);
  assert.deepEqual(p.feed("\n\r\n"), [{ event: "x", data: "1" }]);
});

test("keep-alive comments are ignored; multi-line data is joined", () => {
  const p = new SSEParser();
  const out = p.feed(": ping\n\ndata: a\ndata: b\n\n");
  assert.deepEqual(out, [{ event: "message", data: "a\nb" }]);
});
