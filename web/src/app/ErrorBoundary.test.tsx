import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/shared/api/client";

import { ErrorBoundary } from "./ErrorBoundary";

function Broken({ error }: { error: Error }): never {
  throw error;
}

describe("the error boundary", () => {
  beforeEach(() => {
    vi.spyOn(console, "error").mockImplementation(() => undefined); // React reports every caught error there
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("[UT-WEB-008] shows the page when nothing fails", () => {
    render(<ErrorBoundary>All good</ErrorBoundary>);
    expect(screen.getByText("All good")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("[UT-WEB-008] shows a plain message with a way on, and not the error's own text", () => {
    render(
      <ErrorBoundary>
        <Broken error={new Error("x is not a function")} />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong");
    expect(screen.getByRole("alert")).not.toHaveTextContent("x is not a function");
    expect(screen.getByRole("button", { name: "Load the page again" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "AdBanao" })).toHaveAttribute("href", "/");
  });

  it("[UT-WEB-008] names the request id of a failed API call", () => {
    render(
      <ErrorBoundary>
        <Broken error={new ApiError("Boom", 500, "internal_error", "abc-12345")} />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("abc-12345");
    expect(screen.getByRole("alert")).not.toHaveTextContent("internal_error");
  });
});
