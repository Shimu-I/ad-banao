import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";

import { typingFrames } from "./components/FeatureCards";
import { Home } from "./routes/Home";

const ANN = { id: 1, email: "ann@shop.test", display_name: "Ann", role: "user", has_avatar: false };

let lessMotion = true;
let observers: { callback: IntersectionObserverCallback; stopped: boolean }[] = [];
let calls: string[] = [];

/** Answers as the API does for this person, or for a visitor. */
function signedInAs(user: typeof ANN | null) {
  vi.stubGlobal("fetch", (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(new URL(String(input), location.href), init);
    const path = new URL(request.url).pathname.replace("/api/v1", "");
    calls.push(`${request.method} ${path}`);
    if (path === "/auth/logout") return Promise.resolve(new Response(null, { status: 204 }));
    if (!user) return Promise.resolve(Response.json({ detail: "Not signed in" }, { status: 401 }));
    return Promise.resolve(Response.json(path === "/users/me" ? user : { items: [], unread: 0 }));
  });
}

/** Tells every part that waits for it that it came into view. */
function scrollIntoView() {
  act(() => {
    for (const { callback, stopped } of observers)
      if (!stopped)
        callback([{ isIntersecting: true } as IntersectionObserverEntry], {} as unknown as IntersectionObserver);
  });
}

const renderHome = () =>
  render(
    <QueryClientProvider client={queryClient}>
      <Home />
    </QueryClientProvider>,
  );
const adText = (name: string) => screen.getByRole("textbox", { name });
const step = (name: RegExp) => screen.getByRole("button", { name });

beforeEach(() => {
  lessMotion = true;
  observers = [];
  calls = [];
  signedInAs(null);
  vi.stubGlobal("matchMedia", () => ({ matches: lessMotion }));
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      entry;
      constructor(callback: IntersectionObserverCallback) {
        this.entry = { callback, stopped: false };
        observers.push(this.entry);
      }
      observe() {
        this.entry.stopped = false;
      }
      disconnect() {
        this.entry.stopped = true;
      }
    },
  );
  Element.prototype.scrollIntoView = vi.fn();
});
afterEach(() => {
  cleanup(); // first: a page that is still there would ask the real server again
  vi.useRealTimers();
  vi.unstubAllGlobals();
  queryClient.clear();
  setLang("en");
});

describe("the home page", () => {
  it("[UT-WEB-020] has its words in both languages, with the emphasised words of the headline marked", () => {
    for (const lang of ["en", "bn"] as const) {
      localStorage.setItem("adbanao-lang", lang);
      const { unmount } = renderHome();
      const headline = screen.getByRole("heading", { level: 1 });
      expect(headline.querySelector("em")?.textContent, lang).toMatch(lang === "bn" ? /[ঀ-৿]/ : /stand out/);
      expect(document.body.textContent, lang).not.toMatch(/\b(?:home|nav|feat|ex|faq|fb\d)\.[a-z]/);
      unmount();
    }
  });

  it("[UT-WEB-020] has no accessibility problems, for a visitor and for a signed-in person", async () => {
    const { unmount } = renderHome();
    expect(await accessibilityProblems()).toEqual([]);
    unmount();
    queryClient.clear();
    signedInAs(ANN);
    renderHome();
    await userEvent.click(await screen.findByTestId("avatar"));
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-020] leads visitors to sign-in, sign-up, the notices and every section", () => {
    renderHome();
    const targets = screen.getAllByRole("link").map((link) => link.getAttribute("href"));
    expect(targets).toEqual(expect.arrayContaining(["/signin", "/signup", "/create", "/terms", "/privacy"]));
    for (const target of targets.filter((href) => href?.startsWith("#")))
      expect(document.querySelector(target ?? ""), target ?? "").not.toBeNull();
  });
});

describe("the top bar", () => {
  it("[UT-WEB-003] shows the notification bell in the top bar only when signed in", async () => {
    const { unmount } = renderHome();
    await waitFor(() => {
      expect(calls).toContain("GET /users/me");
    });
    expect(screen.queryByTestId("bell")).toBeNull();
    unmount();
    queryClient.clear();
    signedInAs(ANN);
    renderHome();
    expect(await screen.findByTestId("bell")).toBeInTheDocument();
  });

  it("[UT-WEB-020] shows the account, and the visitor's links again after signing out", async () => {
    signedInAs(ANN);
    renderHome();
    expect(await screen.findByTestId("dashboard-link")).toHaveAttribute("href", "/dashboard");
    const avatar = screen.getByTestId("avatar");
    expect(avatar).toHaveTextContent("A");
    await userEvent.click(avatar);
    expect(screen.getByTestId("account-name")).toHaveTextContent("Ann");
    expect(screen.getByTestId("menu-dashboard")).toBeVisible();
    await userEvent.keyboard("{Escape}");
    expect(avatar).toHaveFocus();
    expect(avatar).toHaveAttribute("aria-expanded", "false");

    await userEvent.click(avatar);
    await userEvent.click(document.body);
    expect(avatar).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(avatar);
    signedInAs(null);
    await userEvent.click(screen.getByTestId("sign-out"));
    await waitFor(() => {
      expect(screen.queryByTestId("avatar")).toBeNull();
    });
    expect(calls).toContain("POST /auth/logout");
    expect(screen.getAllByRole("link", { name: "Sign in" })[0]).toHaveAttribute("href", "/signin");
  });

  it("[UT-WEB-020] shows the photo and the admin link to those who have them", async () => {
    signedInAs({ ...ANN, role: "admin", has_avatar: true });
    renderHome();
    const avatar = await screen.findByTestId("avatar");
    expect(avatar.querySelector("img")?.src).toContain("/users/me/avatar");
    await userEvent.click(avatar);
    expect(screen.getByRole("link", { name: "Admin" })).toHaveAttribute("href", "/admin");
  });

  it("[UT-WEB-020] closes the small-screen menu after a choice, a click beside it and Escape", async () => {
    renderHome();
    const button = screen.getByRole("button", { name: "Open menu" });
    const menu = () => screen.queryByRole("navigation", { name: "Menu" });
    for (const close of [
      () => userEvent.click(document.body),
      () => userEvent.keyboard("{Escape}"),
      () => userEvent.click(within(menu() ?? document.body).getByRole("link", { name: "FAQ" })),
    ]) {
      await userEvent.click(button);
      expect(menu()).toBeInTheDocument();
      await close();
      expect(menu()).toBeNull();
    }
  });
});

describe("the sample ad on the page", () => {
  it("[UT-WEB-020] shows what is typed in the form on the ad, and what is typed on the ad in the form", async () => {
    renderHome();
    const name = screen.getByLabelText("Product Name");
    await userEvent.clear(name);
    await userEvent.type(name, "Silk Sari");
    expect(adText("Product name on the ad")).toHaveTextContent("Silk Sari");

    const onAd = adText("Key feature on the ad");
    onAd.textContent = "Hand woven";
    fireEvent.input(onAd);
    expect(screen.getByLabelText("Key Feature")).toHaveValue("Hand woven");
    const price = adText("Price on the ad");
    price.textContent = "৳2,500";
    fireEvent.input(price);
    expect(screen.getByLabelText("Ad Price")).toHaveValue("2500");
    fireEvent.change(screen.getByRole("slider"), { target: { value: "700" } });
    expect(price).toHaveTextContent("৳700");
    price.focus();
    fireEvent.keyDown(price, { key: "Enter" });
    expect(price).not.toHaveFocus();
  });

  it("[UT-WEB-020] generates only with complete details, and moves the workflow on", async () => {
    renderHome();
    expect(step(/Check for Issues/)).toHaveAttribute("aria-current", "step");
    const name = screen.getByLabelText("Product Name");
    await userEvent.clear(name);
    await userEvent.click(screen.getByRole("button", { name: "Generate Ad" }));
    expect(name).toHaveFocus();
    expect(step(/Add Your Product/)).toHaveAttribute("aria-current", "step");
    await userEvent.type(name, "Silk Sari");
    await userEvent.click(screen.getByRole("button", { name: "Generate Ad" }));
    await waitFor(() => {
      expect(step(/Approve & Export/)).toHaveAttribute("aria-current", "step");
    });
  });

  it("[UT-WEB-020] leads from a workflow step to its place in the sample, and plays the tour once", async () => {
    renderHome();
    await userEvent.click(step(/Add Your Product/));
    expect(screen.getByLabelText("Product Name")).toHaveFocus();
    await userEvent.click(step(/Create Your Ad/));
    expect(adText("Product name on the ad")).toHaveFocus();
    await userEvent.click(step(/Approve & Export/));
    expect(screen.getByRole("button", { name: "Generate Ad" })).toHaveFocus();

    await userEvent.click(screen.getByRole("button", { name: "See How It Works" }));
    expect(document.querySelector("[data-touring]")).not.toBeNull();
    // jsdom knows no animations, so React listens for the event by its old name there.
    fireEvent(step(/Approve & Export/), new Event("webkitAnimationEnd", { bubbles: true }));
    expect(document.querySelector("[data-touring]")).toBeNull();
  });
});

describe("the feature cards", () => {
  it("[UT-WEB-020] types the new price over the end of the old one", () => {
    expect(typingFrames("৳1,299", "৳1,199")).toEqual(["৳1,299", "৳1,29", "৳1,2", "৳1,", "৳1,1", "৳1,19", "৳1,199"]);
  });

  it("[UT-WEB-020] plays a card while it holds the focus, and stops when a finger touches something else", () => {
    lessMotion = false;
    vi.useFakeTimers();
    renderHome();
    const card = document.querySelector('[data-card="2"]');
    const replay = screen.getByRole("button", { name: /re-check/ });
    act(() => {
      replay.focus();
    });
    expect(card).toHaveAttribute("data-playing");
    for (let i = 0; i < 20; i++)
      act(() => {
        vi.advanceTimersByTime(300);
      });
    expect(card).toHaveTextContent("৳1,199");
    expect(card).toHaveTextContent("Checked again");
    fireEvent.click(replay);
    expect(card).toHaveTextContent("Change any detail");
    fireEvent.pointerDown(document.body);
    expect(card).not.toHaveAttribute("data-playing");
    fireEvent.pointerEnter(card ?? document.body);
    expect(card).toHaveAttribute("data-playing");
    fireEvent.pointerLeave(card ?? document.body, { pointerType: "mouse" });
    expect(card).not.toHaveAttribute("data-playing");
  });

  it("[UT-WEB-020] shows the result at once to people who asked for less motion", async () => {
    renderHome();
    await userEvent.click(screen.getByRole("button", { name: /re-check/ }));
    expect(document.querySelector('[data-card="2"]')).toHaveTextContent("Checked again");
  });

  it("[UT-WEB-020] lets the visitor pick a file format and a language", async () => {
    renderHome();
    await userEvent.click(screen.getByRole("button", { name: "JPG" }));
    expect(screen.getByRole("button", { name: "JPG" })).toHaveAttribute("aria-pressed", "true");
    const languages = within(screen.getByRole("group", { name: "Language of the sample" }));
    expect(languages.getByRole("button", { name: "বাংলা" })).toHaveAttribute("aria-pressed", "false");
    await userEvent.tab(); // from the file formats to the languages: the card plays, and turns to Bangla
    await userEvent.tab();
    expect(languages.getByRole("button", { name: "বাংলা" })).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(languages.getByRole("button", { name: "English" }));
    expect(languages.getByRole("button", { name: "English" })).toHaveAttribute("aria-pressed", "true");
  });
});

describe("the examples", () => {
  it("[UT-WEB-020] changes with a click and the arrow keys, and goes round at the end", async () => {
    renderHome();
    const shown = () => within(document.querySelector("#examples") as HTMLElement).getByRole("heading", { level: 3 });
    const numbers = within(screen.getByRole("toolbar"));
    await userEvent.click(numbers.getByRole("button", { name: "Beauty & Care" }));
    expect(shown()).toHaveTextContent("Beauty & Care");
    await userEvent.keyboard("{ArrowRight}{ArrowRight}");
    expect(shown()).toHaveTextContent("Fashion & Clothing");
    expect(numbers.getByRole("button", { name: "Fashion & Clothing" })).toHaveFocus();
    await userEvent.keyboard("{ArrowLeft}x");
    expect(shown()).toHaveTextContent("Electronics & Gadgets");
  });

  it("[UT-WEB-020] puts the example on the sample ad", async () => {
    renderHome();
    await userEvent.click(within(screen.getByRole("toolbar")).getByRole("button", { name: "Food & Bakery" }));
    const picture = screen.getByRole("button", { name: "Try this example: Food & Bakery" });
    fireEvent.pointerMove(picture, { clientX: 40, clientY: 30 });
    await userEvent.click(picture);
    expect(adText("Product name on the ad")).toHaveTextContent("Berry Cheesecake");
    expect(adText("Price on the ad")).toHaveTextContent("৳1,450");
    expect(Element.prototype.scrollIntoView).toHaveBeenCalled();
  });

  it("[UT-WEB-020] writes the numbers in Bangla digits on the Bangla page", () => {
    localStorage.setItem("adbanao-lang", "bn");
    renderHome();
    expect(screen.getByRole("toolbar")).toHaveTextContent("০১০২০৩০৪");
  });
});

describe("the motion of the page", () => {
  it("[UT-WEB-020] lets each part rise in once, when it comes into view, and turns the card", () => {
    lessMotion = false;
    vi.useFakeTimers();
    const turn = vi.fn();
    Element.prototype.animate = turn;
    renderHome();
    expect(document.querySelectorAll('[data-reveal="waiting"]')).toHaveLength(3);
    scrollIntoView();
    expect(document.querySelectorAll('[data-reveal="shown"]')).toHaveLength(3);
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(turn).toHaveBeenCalledOnce();
  });

  it("[UT-WEB-020] holds still for people who asked for less motion", () => {
    renderHome();
    expect(document.querySelectorAll("[data-reveal]")).toHaveLength(0);
    expect(observers).toHaveLength(0);
  });

  it("[UT-WEB-020] moves the shield with the mouse only", () => {
    lessMotion = false;
    renderHome();
    const band = screen.getByRole("region", { name: "Helpful checks. Honest results." });
    band.getBoundingClientRect = () => new DOMRect(0, 0, 100, 100);
    fireEvent.pointerMove(band, { pointerType: "touch", clientX: 100, clientY: 0 });
    expect(band.style.getPropertyValue("--lean-x")).toBe("");
    fireEvent.pointerMove(band, { pointerType: "mouse", clientX: 100, clientY: 0 });
    expect([band.style.getPropertyValue("--lean-x"), band.style.getPropertyValue("--lean-y")]).toEqual(["1", "-1"]);
  });
});
