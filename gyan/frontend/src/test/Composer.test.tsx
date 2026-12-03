import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Composer } from "../components/Composer";

describe("Composer", () => {
  it("sends on Enter and clears after the server accepts", async () => {
    const onSend = vi.fn().mockResolvedValue(true);
    render(<Composer busy={false} maxChars={100} onSend={onSend} onStop={() => {}} />);
    const box = screen.getByLabelText("Message");
    await userEvent.type(box, "hello{Enter}");
    expect(onSend).toHaveBeenCalledWith("hello");
    expect(box).toHaveValue("");
  });

  it("keeps the draft when the send is rejected", async () => {
    const onSend = vi.fn().mockResolvedValue(false);
    render(<Composer busy={false} maxChars={100} onSend={onSend} onStop={() => {}} />);
    const box = screen.getByLabelText("Message");
    await userEvent.type(box, "keep me{Enter}");
    expect(box).toHaveValue("keep me");
  });

  it("Shift+Enter inserts a newline instead of sending", async () => {
    const onSend = vi.fn().mockResolvedValue(true);
    render(<Composer busy={false} maxChars={100} onSend={onSend} onStop={() => {}} />);
    await userEvent.type(screen.getByLabelText("Message"), "a{Shift>}{Enter}{/Shift}b");
    expect(onSend).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Message")).toHaveValue("a\nb");
  });

  it("shows Stop while busy and blocks over-limit sends", async () => {
    const onStop = vi.fn();
    const { rerender } = render(<Composer busy maxChars={5} onSend={vi.fn()} onStop={onStop} />);
    await userEvent.click(screen.getByLabelText("Stop generating"));
    expect(onStop).toHaveBeenCalled();
    rerender(<Composer busy={false} maxChars={5} onSend={vi.fn()} onStop={onStop} />);
    await userEvent.type(screen.getByLabelText("Message"), "too long");
    expect(screen.getByLabelText("Send message")).toBeDisabled();
  });
});
