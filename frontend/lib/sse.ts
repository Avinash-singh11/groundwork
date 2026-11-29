// Server-Sent Events parser for a fetch() response body.
//
// Why not the browser's EventSource? It can only send GET requests, and /api/ask is a POST (the question is in
// the JSON body). So we read the stream with fetch and parse the SSE text format ourselves:
//   event: token            <- the event name
//   data: {"text": "Hi"}    <- the payload (several data lines are joined with "\n")
//   (blank line)            <- dispatch the event
//   : ping                  <- a comment (the backend's keep-alive); ignored
// Network chunks can end anywhere, even mid-line, so unfinished text waits in a buffer for the next chunk.

export interface SSEEvent {
  event: string;
  data: string;
}

export class SSEParser {
  private buffer = "";
  private eventName = "";
  private dataLines: string[] = [];

  /** Feed the next decoded text chunk; returns the events completed by it. */
  feed(chunk: string): SSEEvent[] {
    this.buffer += chunk;
    const out: SSEEvent[] = [];
    for (;;) {
      const nl = this.buffer.search(/\r\n|\r|\n/);
      if (nl === -1) break;
      // A "\r" at the very end may be the first half of "\r\n": wait for the next chunk.
      if (this.buffer[nl] === "\r" && nl === this.buffer.length - 1) break;
      const sep = this.buffer.startsWith("\r\n", nl) ? 2 : 1;
      const line = this.buffer.slice(0, nl);
      this.buffer = this.buffer.slice(nl + sep);
      this.line(line, out);
    }
    return out;
  }

  private line(line: string, out: SSEEvent[]): void {
    if (line === "") {
      if (this.dataLines.length > 0) {
        out.push({ event: this.eventName || "message", data: this.dataLines.join("\n") });
      }
      this.eventName = "";
      this.dataLines = [];
      return;
    }
    if (line.startsWith(":")) return; // comment / keep-alive
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    let value = colon === -1 ? "" : line.slice(colon + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    if (field === "event") this.eventName = value;
    else if (field === "data") this.dataLines.push(value);
    // "id" and "retry" are not used by this API.
  }
}
