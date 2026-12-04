import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { Header } from "@/components/Header";
import i18n, { setLang } from "@/i18n";
import { en } from "@/locales/en";

import { Home } from "./Home";

beforeEach(() => setLang("en"));

describe("Home", () => {
  it("shows the headline and the main sections", () => {
    render(<Home />);
    expect(screen.getByRole("heading", { level: 1, name: en.h1 })).toBeInTheDocument();
    for (const id of ["features", "how", "examples", "faq"]) {
      expect(document.getElementById(id), id).not.toBeNull();
    }
  });

  it("links the call to action to the sign-up screen", () => {
    render(<Home />);
    expect(screen.getByRole("link", { name: new RegExp(en.trySample) })).toHaveAttribute("href", "/index.html#signup");
  });

  it("lists every question of the FAQ", () => {
    render(<Home />);
    const faq = document.getElementById("faq")!;
    expect(within(faq).getAllByText(/\?$/)).toHaveLength(4);
  });
});

describe("language and theme", () => {
  it("switches the whole page to Bangla and remembers it", async () => {
    render(
      <>
        <Header />
        <Home />
      </>,
    );
    await userEvent.click(screen.getAllByRole("button", { name: en["aria.lang"] })[0]!);
    await waitFor(() => expect(i18n.language).toBe("bn"));
    await waitFor(() => expect(screen.getByRole("heading", { level: 1 }).textContent).not.toBe(en.h1));
    expect(localStorage.getItem("adbanao-lang")).toBe("bn");
    expect(document.documentElement.lang).toBe("bn");
  });

  it("toggles dark mode and remembers it", async () => {
    document.documentElement.dataset.theme = "light";
    render(<Header />);
    await userEvent.click(screen.getByRole("button", { name: en["aria.theme"] }));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("adbanao-theme")).toBe("dark");
  });
});
