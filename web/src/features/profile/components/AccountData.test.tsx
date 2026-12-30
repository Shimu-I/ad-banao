import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AccountData } from "./AccountData";

afterEach(() => {
  vi.unstubAllGlobals();
  document.getElementById("delete-account-root")?.remove(); // the dialog lives outside the rendered tree
});

describe("your data and account", () => {
  it("[UT-WEB-003] asks for the password and a tick before it will delete, and shows a wrong password", async () => {
    const fetchMock = vi.fn(
      async () => new Response(JSON.stringify({ error: { message: "That password is not right." } }), { status: 400 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<AccountData />);
    fireEvent.click(screen.getByTestId("delete-open"));
    expect(screen.queryByTestId("delete-password")).toBeNull(); // the first screen only warns
    fireEvent.click(screen.getByTestId("delete-continue"));
    const confirm = screen.getByTestId<HTMLButtonElement>("delete-confirm");
    expect(confirm.disabled).toBe(true);
    fireEvent.change(screen.getByTestId("delete-password"), { target: { value: "wrong" } });
    expect(confirm.disabled).toBe(true); // still needs the tick
    fireEvent.click(screen.getByTestId("delete-sure"));
    expect(confirm.disabled).toBe(true); // and the word
    fireEvent.change(screen.getByTestId("delete-word"), { target: { value: "DELETE" } });
    expect(confirm.disabled).toBe(false);
    fireEvent.click(confirm);
    await waitFor(() => {
      expect(screen.getByTestId("delete-error").textContent).toBe("That password is not right.");
    });
    const [request] = fetchMock.mock.calls[0] as unknown as [Request];
    expect(request.url).toContain("/users/me/delete");
    expect(await request.json()).toEqual({ password: "wrong" });
  });

  it("[UT-WEB-003] keeps the delete warning open when the page under it is replaced, and closes from its cross, Escape or outside", async () => {
    const { unmount } = render(<AccountData />);
    fireEvent.click(screen.getByTestId("delete-open"));
    expect(screen.getByTestId("delete-warn")).toBeTruthy();
    unmount(); // the page re-renders or is swapped while the person is reading
    await act(async () => {
      await new Promise((r) => setTimeout(r, 50));
    });
    expect(screen.getByTestId("delete-warn")).toBeTruthy();
    fireEvent.mouseDown(screen.getByTestId("delete-warn")); // a press inside the box does not close it
    expect(screen.getByTestId("delete-warn")).toBeTruthy();
    expect(screen.queryByText("Keep my account")).toBeNull();
    const closers = [
      () => fireEvent.click(screen.getByLabelText("Close")),
      () => fireEvent.keyDown(document, { key: "Escape" }),
      () => fireEvent.mouseDown(document.querySelector(".confirm-back") as Element),
    ];
    for (const close of closers) {
      render(<AccountData />);
      if (!screen.queryByTestId("delete-warn")) fireEvent.click(screen.getByTestId("delete-open"));
      await act(async () => close());
      expect(screen.queryByTestId("delete-warn")).toBeNull();
      cleanup();
    }
  });

  it("[UT-WEB-003] downloads the backup file", async () => {
    const fetchMock = vi.fn(async () => new Response(new Blob(["zip"]), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    const made = vi.fn(() => "blob:backup");
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: made, revokeObjectURL: vi.fn() }));
    render(<AccountData />);
    fireEvent.click(screen.getByTestId("backup-download"));
    await waitFor(() => {
      expect(screen.getByTestId("backup-note").textContent).toContain("downloaded");
    });
    expect((fetchMock.mock.calls[0] as unknown as [Request])[0].url).toContain("/users/me/export");
    expect(made).toHaveBeenCalled();
  });

  it("[UT-WEB-003] sends a chosen backup file and says what came back", async () => {
    const fetchMock = vi.fn(
      async () => new Response(JSON.stringify({ brands: 1, products: 2, ads: 3 }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<AccountData />);
    const file = new File(["zip"], "backup.zip", { type: "application/zip" });
    fireEvent.change(screen.getByTestId("restore-file"), { target: { files: [file] } });
    await waitFor(() => {
      expect(screen.getByTestId("restore-note").textContent).toContain("Restored 1 brands, 2 products and 3 ads");
    });
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toContain("/users/me/import");
    expect(init.body).toBeInstanceOf(FormData);
  });

  it("[UT-WEB-003] shows the reason when a file is refused", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () => new Response(JSON.stringify({ error: { message: "That is not a ZIP file." } }), { status: 400 }),
      ),
    );
    render(<AccountData />);
    fireEvent.change(screen.getByTestId("restore-file"), { target: { files: [new File(["x"], "x.zip")] } });
    await waitFor(() => {
      expect(screen.getByTestId("restore-note").textContent).toBe("That is not a ZIP file.");
    });
  });
});
