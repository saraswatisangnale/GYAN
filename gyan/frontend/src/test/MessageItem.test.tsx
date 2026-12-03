import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Message } from "../api/types";
import { MessageItem } from "../components/MessageItem";

const base: Message = {
  id: "m1", seq: 2, role: "assistant", content: "Partial answer", status: "complete",
  created_at: "2026-12-03T00:00:00Z", model: "claude-opus-5-5",
};

describe("MessageItem status honesty", () => {
  it("labels completed Phase 1 answers as not independently checked", () => {
    render(<MessageItem message={base} />);
    expect(screen.getByText("not independently checked")).toBeInTheDocument();
  });

  it("marks cancelled replies as partial", () => {
    render(<MessageItem message={{ ...base, status: "cancelled" }} />);
    expect(screen.getByRole("status")).toHaveTextContent(/stopped by you/i);
    expect(screen.queryByText("not independently checked")).toBeNull();
  });

  it("shows the error code for failed replies", () => {
    render(<MessageItem message={{ ...base, status: "error", error_code: "provider_auth", error_message: "bad key" }} />);
    expect(screen.getByRole("status")).toHaveTextContent("provider_auth");
  });

  it("flags truncation and refusals from stop_reason", () => {
    const { rerender } = render(<MessageItem message={{ ...base, stop_reason: "max_tokens" }} />);
    expect(screen.getByRole("status")).toHaveTextContent(/truncated/);
    rerender(<MessageItem message={{ ...base, stop_reason: "refusal" }} />);
    expect(screen.getByRole("status")).toHaveTextContent(/declined/);
  });
});
