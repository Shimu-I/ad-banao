import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Trash2 } from "lucide-react";
import { createRef } from "react";
import { describe, expect, it, vi } from "vitest";

import { accessibilityProblems } from "@/shared/testing/axe";

import { Button, buttonStyles, Checkbox, IconButton, Input, Select, Textarea } from ".";

describe("Button", () => {
  it("[UT-WEB-012] does not send a form unless told to", () => {
    render(<Button>Save</Button>);
    expect(screen.getByRole("button", { name: "Save" })).toHaveAttribute("type", "button");
  });

  it("[UT-WEB-012] runs onClick, but not while it is loading or disabled", async () => {
    const onClick = vi.fn();
    const { rerender } = render(<Button onClick={onClick}>Save</Button>);
    await userEvent.click(screen.getByRole("button"));
    rerender(
      <Button onClick={onClick} loading>
        Save
      </Button>,
    );
    await userEvent.click(screen.getByRole("button"));
    rerender(
      <Button onClick={onClick} disabled>
        Save
      </Button>,
    );
    await userEvent.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("[UT-WEB-012] says that it is busy, keeps the focus and does not send its form again", async () => {
    const onSubmit = vi.fn((event: React.SubmitEvent) => {
      event.preventDefault();
    });
    render(
      <form onSubmit={onSubmit}>
        <Button type="submit" loading>
          Save
        </Button>
      </form>,
    );
    const button = screen.getByRole("button", { name: "Save" });
    await userEvent.click(button);
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(button).toHaveFocus();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("[UT-WEB-012] lends its look to links", () => {
    expect(buttonStyles({ variant: "secondary" })).toContain("bg-surface");
  });

  it("[UT-WEB-012] has no accessibility problems, with text or with only an icon", async () => {
    render(
      <>
        <Button>Save</Button>
        <Button variant="danger" loading>
          Delete
        </Button>
        <IconButton label="Remove photo" icon={Trash2} />
        <IconButton label="Remove logo" icon={Trash2} loading />
      </>,
    );
    expect(screen.getByRole("button", { name: "Remove photo" })).toBeInTheDocument();
    expect(await accessibilityProblems()).toEqual([]);
  });
});

describe.each([
  ["Input", Input, "textbox"],
  ["Textarea", Textarea, "textbox"],
  ["Select", Select, "combobox"],
  ["Checkbox", Checkbox, "checkbox"],
] as const)("%s", (_name, Component, role) => {
  // The four take the same texts; their other props differ, and this test uses none of those.
  const Control = Component as typeof Input;

  it("[UT-WEB-012] is named by its label, and describes itself with the hint and the error", () => {
    render(<Control label="Brand" hint="As on your shop sign" error="Write a name" aria-describedby="more" />);
    const control = screen.getByRole(role, { name: "Brand" });
    expect(control).toBeInvalid();
    expect(control).toHaveAccessibleDescription("Write a name As on your shop sign");
    expect(control.getAttribute("aria-describedby")).toContain("more");
  });

  it("[UT-WEB-012] is valid and has no description without them", () => {
    render(<Control label="Brand" />);
    expect(screen.getByRole(role)).toBeValid();
    expect(screen.getByRole(role)).not.toHaveAttribute("aria-describedby");
  });

  it("[UT-WEB-012] hands its element to a ref, as React Hook Form needs, and keeps a given id", () => {
    const ref = createRef<HTMLInputElement>();
    render(<Control label="Brand" ref={ref} id="brand" name="brand" />);
    expect(ref.current).toBe(screen.getByRole(role));
    expect(ref.current).toHaveAttribute("id", "brand");
  });

  it("[UT-WEB-012] has no accessibility problems", async () => {
    render(<Control label="Brand" hint="As on your shop sign" error="Write a name" />);
    expect(await accessibilityProblems()).toEqual([]);
  });
});

it("[UT-WEB-012] Select offers its options and Checkbox is ticked by its label", async () => {
  render(
    <>
      <Select label="Language">
        <option value="en">English</option>
        <option value="bn">বাংলা</option>
      </Select>
      <Checkbox label="I agree" />
    </>,
  );
  await userEvent.selectOptions(screen.getByRole("combobox"), "bn");
  await userEvent.click(screen.getByText("I agree"));
  expect(screen.getByRole("combobox")).toHaveValue("bn");
  expect(screen.getByRole("checkbox")).toBeChecked();
});
