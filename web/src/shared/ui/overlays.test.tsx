import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode, useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { accessibilityProblems } from "@/shared/testing/axe";

import { Button, Dialog, Input, Sheet, ToastProvider, Tooltip, useToast } from ".";
import { TOAST_MS } from "./Toast";

afterEach(() => {
  vi.useRealTimers();
});

describe.each([
  ["Dialog", Dialog],
  ["Sheet", Sheet],
])("%s", (_name, Overlay) => {
  function Example({ onClose }: { onClose?: () => void }) {
    const [open, setOpen] = useState(false);
    return (
      <>
        <Button
          onClick={() => {
            setOpen(true);
          }}
        >
          Rename
        </Button>
        <Overlay
          open={open}
          onClose={() => {
            onClose?.();
            setOpen(false);
          }}
          title="Rename the brand"
          description="Your ads keep the old name."
          footer={
            <Button
              onClick={() => {
                setOpen(false);
              }}
            >
              Save
            </Button>
          }
        >
          <Input label="New name" />
        </Overlay>
      </>
    );
  }

  it("[UT-WEB-013] shows nothing until it is opened, then has a name and a description", async () => {
    render(<Example />);
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Rename" }));
    const dialog = screen.getByRole("dialog", { name: "Rename the brand" });
    expect(dialog).toHaveAccessibleDescription("Your ads keep the old name.");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-013] stays open in React's strict mode and tells its owner once when the person closes it", async () => {
    const onClose = vi.fn();
    render(<Example onClose={onClose} />, { wrapper: StrictMode });
    await userEvent.click(screen.getByRole("button", { name: "Rename" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(onClose).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("[UT-WEB-013] forgets what was typed when its owner closes it", async () => {
    render(<Example />);
    await userEvent.click(screen.getByRole("button", { name: "Rename" }));
    await userEvent.type(screen.getByRole("textbox"), "Rongdhonu");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await userEvent.click(screen.getByRole("button", { name: "Rename" }));
    expect(screen.getByRole("textbox")).toHaveValue("");
  });
});

describe("Toast", () => {
  function Example({ tone }: { tone?: "success" | "error" }) {
    const toast = useToast();
    return (
      <Button
        onClick={() => {
          toast("Brand saved", tone);
        }}
      >
        Save
      </Button>
    );
  }
  const show = (tone?: "success" | "error") => {
    render(<Example tone={tone} />, { wrapper: ToastProvider });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
  };
  const wait = (time: number) => {
    act(() => {
      vi.advanceTimersByTime(time);
    });
  };

  it("[UT-WEB-013] announces the message and takes it away after a while", () => {
    vi.useFakeTimers();
    show("success");
    expect(screen.getByText("Brand saved").closest("[aria-live=polite]")).not.toBeNull();
    wait(TOAST_MS - 1);
    expect(screen.getByText("Brand saved")).toBeInTheDocument();
    wait(1);
    expect(screen.queryByText("Brand saved")).toBeNull();
  });

  it("[UT-WEB-013] waits while the pointer or the focus is on it", () => {
    vi.useFakeTimers();
    show();
    const message = screen.getByText("Brand saved");
    fireEvent.pointerEnter(message);
    wait(TOAST_MS * 2);
    expect(message).toBeInTheDocument();
    fireEvent.pointerLeave(message);
    act(() => {
      screen.getByRole("button", { name: "Close this message" }).focus();
    });
    wait(TOAST_MS * 2);
    expect(message).toBeInTheDocument();
    act(() => {
      screen.getByRole("button", { name: "Close this message" }).blur();
    });
    wait(TOAST_MS);
    expect(message).not.toBeInTheDocument();
  });

  it("[UT-WEB-013] keeps an error until it is closed", () => {
    vi.useFakeTimers();
    show("error");
    wait(TOAST_MS * 10);
    expect(screen.getByRole("alert")).toHaveTextContent("Brand saved");
    fireEvent.click(screen.getByRole("button", { name: "Close this message" }));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("[UT-WEB-013] has no accessibility problems", async () => {
    show("error");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-013] says what is missing when there is no provider", () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined); // React reports the throw there
    expect(() => render(<Example />)).toThrow("ToastProvider");
    vi.restoreAllMocks();
  });
});

describe("Tooltip", () => {
  const example = (
    <Tooltip text="Your price is not on the ad">{(trigger) => <Button {...trigger}>Check</Button>}</Tooltip>
  );

  it("[UT-WEB-013] shows on keyboard focus, describes the button, and hides on Escape and when the focus leaves", async () => {
    render(example);
    await userEvent.tab();
    expect(screen.getByRole("tooltip")).toBeInTheDocument();
    expect(screen.getByRole("button")).toHaveAccessibleDescription("Your price is not on the ad");
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.keyboard("a{Escape}");
    expect(screen.queryByRole("tooltip")).toBeNull();
    await userEvent.tab();
    await userEvent.tab();
    expect(screen.getByRole("tooltip")).toBeInTheDocument();
    await userEvent.tab();
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("[UT-WEB-013] stays while the pointer moves from the button onto the text", async () => {
    render(example);
    await userEvent.hover(screen.getByRole("button"));
    await userEvent.hover(screen.getByRole("tooltip"));
    expect(screen.getByRole("tooltip")).toBeInTheDocument();
    await userEvent.unhover(screen.getByRole("tooltip"));
    expect(screen.queryByRole("tooltip")).toBeNull();
  });
});
