import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Package } from "lucide-react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/shared/api/client";
import { accessibilityProblems } from "@/shared/testing/axe";

import { Button, EmptyState, ErrorState, Skeleton, SkeletonGroup, Tabs } from ".";

describe("Tabs", () => {
  const TABS = [
    { id: "ads", label: "Ads", content: "Your ads" },
    { id: "brands", label: "Brands", content: "Your brands" },
    { id: "products", label: "Products", content: "Your products" },
  ] as const;
  function Example() {
    const [value, setValue] = useState<(typeof TABS)[number]["id"]>("ads");
    return <Tabs label="Dashboard" tabs={TABS} value={value} onChange={setValue} />;
  }
  const isOpen = (name: string) => {
    expect(screen.getByRole("tab", { name })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel", { name })).toHaveTextContent(`Your ${name.toLowerCase()}`);
  };

  it("[UT-WEB-014] shows the panel of the tab that was clicked", async () => {
    render(<Example />);
    isOpen("Ads");
    await userEvent.click(screen.getByRole("tab", { name: "Brands" }));
    isOpen("Brands");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-014] moves with the arrow keys, Home and End, round the ends", async () => {
    render(<Example />);
    await userEvent.tab();
    for (const [key, name] of [
      ["{ArrowLeft}", "Products"],
      ["{ArrowRight}", "Ads"],
      ["{ArrowRight}", "Brands"],
      ["{End}", "Products"],
      ["{Home}", "Ads"],
      ["x", "Ads"],
    ]) {
      await userEvent.keyboard(key);
      isOpen(name);
      expect(screen.getByRole("tab", { name })).toHaveFocus();
    }
  });

  it("[UT-WEB-014] is one stop for the Tab key", () => {
    render(<Example />);
    expect(screen.getAllByRole("tab").map((tab) => tab.tabIndex)).toEqual([0, -1, -1]);
  });

  it("[UT-WEB-014] shows no panel for an id it does not have", () => {
    render(<Tabs<string> label="Dashboard" tabs={TABS} value="gone" onChange={vi.fn()} />);
    expect(screen.queryByRole("tabpanel")).toBeNull();
  });
});

describe("the states of a list", () => {
  it("[UT-WEB-014] loading: says so once, whatever the number of shapes", async () => {
    render(
      <SkeletonGroup>
        <Skeleton />
        <Skeleton className="h-10" />
      </SkeletonGroup>,
    );
    expect(screen.getByRole("status")).toHaveTextContent(/^Loading$/);
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-014] empty: says what to do next", async () => {
    render(
      <EmptyState
        icon={Package}
        title="No products yet"
        description="Add one."
        action={<Button>Add a product</Button>}
      />,
    );
    expect(screen.getByRole("heading", { name: "No products yet" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add a product" })).toBeInTheDocument();
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-014] failed: gives the request id, not the error's own text, and tries again", async () => {
    const onRetry = vi.fn();
    render(<ErrorState error={new ApiError("Boom", 500, "internal_error", "abc-12345")} onRetry={onRetry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("abc-12345");
    expect(screen.getByRole("alert")).not.toHaveTextContent(/Boom|internal_error/);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledOnce();
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-014] failed: takes its own words, and needs neither an error nor a retry", () => {
    render(<ErrorState title="No brands" description="Sign in again." />);
    expect(screen.getByRole("alert")).toHaveTextContent("No brandsSign in again.");
    expect(screen.queryByRole("button")).toBeNull();
  });
});
