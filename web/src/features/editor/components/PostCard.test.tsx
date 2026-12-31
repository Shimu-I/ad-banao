import { fireEvent, render, screen } from "@testing-library/react";
import { useReducer, useState } from "react";
import { describe, expect, it } from "vitest";

import { makeSession } from "../session";
import { testSpec } from "../testing/spec";
import { PostCard } from "./PostCard";

function Card() {
  const [, redraw] = useReducer((count: number) => count + 1, 0);
  const [ed] = useState(() => makeSession(redraw, testSpec));
  return <PostCard ed={ed} />;
}

describe("the box with the post text", () => {
  it("says how long the text is, and stops at what the platform takes", () => {
    render(<Card />);
    const box = screen.getByTestId<HTMLTextAreaElement>("post-text");
    for (const [platform, limit] of [
      ["Facebook", 3000],
      ["Instagram", 2200],
      ["WhatsApp", 700],
    ] as const) {
      fireEvent.click(screen.getByRole("button", { name: platform }));
      expect(box).toHaveAttribute("maxlength", String(limit));
      expect(box).toHaveAccessibleDescription(`${String(box.value.length)} of ${String(limit)} characters`);
    }
    fireEvent.change(box, { target: { value: "My words" } });
    expect(box).toHaveAccessibleDescription("8 of 700 characters");
  });
});
