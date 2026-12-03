/**
 * Incremental parser for the text/event-stream format.
 *
 * EventSource only supports GET, but our streaming endpoints are POSTs (they create
 * messages), so we read the fetch body ourselves. Network chunks can split an event
 * anywhere — even mid-line — so the parser buffers until a blank line ends an event.
 */
export interface RawSSE {
  event: string;
  data: string;
}

export class SSEParser {
  private buffer = "";

  feed(chunk: string): RawSSE[] {
    this.buffer += chunk.replace(/\r\n?/g, "\n");
    const out: RawSSE[] = [];
    let idx: number;
    while ((idx = this.buffer.indexOf("\n\n")) !== -1) {
      const block = this.buffer.slice(0, idx);
      this.buffer = this.buffer.slice(idx + 2);
      let event = "message";
      const data: string[] = [];
      for (const line of block.split("\n")) {
        if (line.startsWith(":")) continue; // comment / keep-alive
        const colon = line.indexOf(":");
        const field = colon === -1 ? line : line.slice(0, colon);
        let value = colon === -1 ? "" : line.slice(colon + 1);
        if (value.startsWith(" ")) value = value.slice(1);
        if (field === "event") event = value;
        else if (field === "data") data.push(value);
      }
      if (data.length) out.push({ event, data: data.join("\n") });
    }
    return out;
  }
}
