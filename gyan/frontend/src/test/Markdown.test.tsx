import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Markdown } from "../components/Markdown";

describe("Markdown (untrusted model output)", () => {
  it("renders raw HTML as text, never as elements", () => {
    const { container } = render(<Markdown text={'Hi <img src=x onerror="alert(1)"> <script>alert(2)</script>'} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
  });

  it("strips javascript: URLs and hardens links", () => {
    render(<Markdown text={"[bad](javascript:alert(1)) and [good](https://example.com)"} />);
    const bad = screen.getByText("bad").closest("a")!;
    expect(bad.getAttribute("href") ?? "").not.toMatch(/javascript/i);
    const good = screen.getByText("good").closest("a")!;
    expect(good).toHaveAttribute("href", "https://example.com");
    expect(good).toHaveAttribute("rel", expect.stringContaining("noopener"));
  });

  it("renders GFM tables and highlighted code blocks", () => {
    const { container } = render(<Markdown text={"| a | b |\n|---|---|\n| 1 | 2 |\n\n```python\nx = 1\n```"} />);
    expect(container.querySelector("table")).not.toBeNull();
    expect(container.querySelector("pre code.hljs, pre code.language-python")).not.toBeNull();
  });
});
