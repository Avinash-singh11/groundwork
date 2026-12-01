// R6: the guarded answer ends with an EVIDENCE block of exact quotes (backend/groundwork/guardrails/quotes.py).
// While the answer streams, that block is not shown as answer text: the verified quotes arrive in the `done` event
// and are shown under the answer instead.

// Same rule as the backend's EVIDENCE_LINE: "EVIDENCE:", also "**Evidence:**" or "## Evidence".
const MARKER = /^\s*(?:#{1,6}\s*)?\**\s*evidence\s*\**\s*:?\s*\**\s*$/i;
const WORD = "evidence:";

/** The answer text without its evidence block. streaming = also hide a last line that may be the marker arriving in
 * pieces ("EVI"), so it never flashes on screen. The last marker wins, as in the backend. */
export function answerBody(text: string, streaming = false): string {
  const lines = text.split("\n");
  let cut = -1;
  lines.forEach((line, i) => {
    if (MARKER.test(line)) cut = i;
  });
  let body = cut >= 0 ? lines.slice(0, cut) : lines;
  if (streaming && cut < 0 && body.length > 0) {
    const last = body[body.length - 1].replace(/^[\s#*]+/, "").toLowerCase();
    if (last !== "" && WORD.startsWith(last)) body = body.slice(0, -1);
  }
  return cut >= 0 || body.length !== lines.length ? body.join("\n").trimEnd() : text;
}
