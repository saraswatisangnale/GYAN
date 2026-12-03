import { describe, expect, it } from "vitest";
import { SSEParser } from "../api/sse";

describe("SSEParser", () => {
  it("parses complete events", () => {
    const p = new SSEParser();
    expect(p.feed('event: delta\ndata: {"text":"hi"}\n\nevent: done\ndata: {}\n\n')).toEqual([
      { event: "delta", data: '{"text":"hi"}' },
      { event: "done", data: "{}" },
    ]);
  });

  it("buffers events split across arbitrary chunk boundaries", () => {
    const p = new SSEParser();
    const stream = 'event: delta\ndata: {"text":"a b"}\n\nevent: done\ndata: {"x":1}\n\n';
    const out = [];
    for (const ch of stream) out.push(...p.feed(ch)); // worst case: one character per chunk
    expect(out.map((e) => e.event)).toEqual(["delta", "done"]);
    expect(JSON.parse(out[0].data).text).toBe("a b");
  });

  it("handles CRLF, comments and multi-line data", () => {
    const p = new SSEParser();
    expect(p.feed(": keep-alive\r\nevent: x\r\ndata: one\r\ndata: two\r\n\r\n")).toEqual([
      { event: "x", data: "one\ntwo" },
    ]);
  });

  it("does not emit an unterminated event", () => {
    const p = new SSEParser();
    expect(p.feed("event: delta\ndata: {}")).toEqual([]);
    expect(p.feed("\n\n")).toHaveLength(1);
  });
});
