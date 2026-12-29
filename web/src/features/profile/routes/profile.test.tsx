import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { cutSquare } from "../avatarCrop";
import { Profile } from "./Profile";

vi.mock("../avatarCrop", async (original) => ({
  ...(await original<typeof import("../avatarCrop")>()),
  cutSquare: vi.fn(() => Promise.resolve(new Blob(["jpg"], { type: "image/jpeg" }))), // jsdom cannot draw
}));

const RINA = {
  id: 1,
  email: "rina@shop.test",
  display_name: "Rina",
  business_name: "Shonar Gram",
  phone: null,
  language: "bn",
  role: "user",
  has_avatar: false,
};
const photo = new File(["png"], "me.png", { type: "image/png" });

/** A picture that loads, or not, as soon as it has an address; jsdom loads none. */
function pictures(load: boolean): void {
  vi.stubGlobal(
    "Image",
    class {
      naturalWidth = 1000;
      naturalHeight = 500;
      onload = () => undefined;
      onerror = () => undefined;
      #src = "";
      get src() {
        return this.#src;
      }
      set src(address: string) {
        this.#src = address;
        queueMicrotask(() => {
          if (load) this.onload();
          else this.onerror();
        });
      }
    },
  );
}

beforeEach(() => {
  queryClient.clear();
  vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:me", revokeObjectURL: vi.fn() }));
  HTMLElement.prototype.setPointerCapture = vi.fn();
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the profile page", () => {
  it("[UT-WEB-039] shows who is signed in, and saves the details with an emptied field as nothing", async () => {
    const calls = fakeApi({
      "GET /users/me": [[200, RINA]],
      "PATCH /users/me": [[200, { ...RINA, display_name: "Rina Akter" }]],
    });
    await renderPage(Profile);
    expect(await screen.findByText("Signed in as rina@shop.test")).toBeInTheDocument();
    expect(screen.getByTestId("profile-language")).toHaveValue("bn");
    await userEvent.clear(screen.getByTestId("profile-business"));
    await userEvent.type(screen.getByTestId("profile-name"), " Akter ");
    await userEvent.click(screen.getByTestId("profile-save"));
    expect(await screen.findByText("Saved.")).toBeInTheDocument();
    expect(calls.at(-1)).toEqual({
      call: "PATCH /users/me",
      body: { display_name: "Rina Akter", business_name: null, phone: null, language: "bn" },
    });
  });

  it("[UT-WEB-039] asks for a name before it sends anything, and shows why the server refused", async () => {
    const calls = fakeApi({
      "GET /users/me": [[200, RINA]],
      "PATCH /users/me": [[400, refusal("bad_request", "That phone number is not right.")]],
    });
    await renderPage(Profile);
    await userEvent.clear(await screen.findByTestId("profile-name"));
    await userEvent.click(screen.getByTestId("profile-save"));
    expect(await screen.findByText("Name is required.")).toBeInTheDocument();
    expect(calls).toHaveLength(1);
    await userEvent.type(screen.getByTestId("profile-name"), "Rina");
    await userEvent.click(screen.getByTestId("profile-save"));
    expect(await screen.findByTestId("profile-error")).toHaveTextContent("That phone number is not right.");
  });

  it("[UT-WEB-039] changes the password and empties the boxes, but keeps them after a refusal", async () => {
    const calls = fakeApi({
      "GET /users/me": [[200, RINA]],
      "POST /users/me/password": [[400, refusal("bad_request", "Your current password is not right.")], [204]],
    });
    await renderPage(Profile);
    await userEvent.type(await screen.findByTestId("password-current"), "old-words");
    await userEvent.type(screen.getByTestId("password-new"), "short");
    await userEvent.click(screen.getByTestId("password-save"));
    expect(await screen.findByText("New password must be 8 or more characters.")).toBeInTheDocument();
    expect(calls).toHaveLength(1);
    await userEvent.type(screen.getByTestId("password-new"), "-no-more");
    await userEvent.click(screen.getByTestId("password-save"));
    expect(await screen.findByTestId("password-error")).toHaveTextContent("Your current password is not right.");
    expect(screen.getByTestId("password-new")).toHaveValue("short-no-more");
    await userEvent.click(screen.getByTestId("password-save"));
    expect(await screen.findByText("Password changed. Other devices were signed out.")).toBeInTheDocument();
    expect(screen.getByTestId("password-current")).toHaveValue("");
    expect(calls.at(-1)?.body).toEqual({ current_password: "old-words", new_password: "short-no-more" });
  });

  it("[UT-WEB-039] cuts the photo as it was dragged and zoomed, saves it and can remove it again", async () => {
    pictures(true);
    const calls = fakeApi({
      "GET /users/me": [[200, RINA]],
      "POST /users/me/avatar": [[200, { ...RINA, has_avatar: true }]],
      "DELETE /users/me/avatar": [[200, RINA]],
    });
    await renderPage(Profile);
    fireEvent.change(await screen.findByTestId("photo-pick"), { target: { files: [photo] } });
    const frame = await screen.findByTestId("crop-frame");
    fireEvent.change(screen.getByTestId("crop-zoom"), { target: { value: "2" } });
    fireEvent.pointerMove(frame, { clientX: 50 }); // not pressed yet: nothing moves
    fireEvent.pointerDown(frame, { clientX: 0, clientY: 0, pointerId: 1 });
    fireEvent.pointerMove(frame, { clientX: -84, clientY: 0 });
    fireEvent.pointerUp(frame);
    await userEvent.click(screen.getByTestId("crop-save"));
    expect(await screen.findByTestId("profile-photo")).toBeInTheDocument();
    expect(screen.queryByTestId("crop")).toBeNull();
    expect(vi.mocked(cutSquare).mock.calls[0][1]).toEqual({ zoom: 2, fx: 60, fy: 50 });
    expect(calls.at(-1)).toEqual({ call: "POST /users/me/avatar", body: { files: 1 } });
    await userEvent.click(screen.getByTestId("photo-remove"));
    await waitFor(() => {
      expect(screen.queryByTestId("profile-photo")).toBeNull();
    });
  });

  it("[UT-WEB-039] keeps the photo dialog open when saving fails, and refuses what is not a picture", async () => {
    pictures(true);
    fakeApi({
      "GET /users/me": [[200, RINA]],
      "POST /users/me/avatar": [[413, refusal("too_large", "The photo is too large.")]],
    });
    await renderPage(Profile);
    const pick = await screen.findByTestId("photo-pick");
    fireEvent.change(pick, { target: { files: [new File(["x"], "a.txt", { type: "text/plain" })] } });
    expect(await screen.findByText("Please choose an image.")).toBeInTheDocument();
    fireEvent.change(pick, { target: { files: [photo] } });
    await userEvent.click(await screen.findByTestId("crop-save"));
    expect(await screen.findByTestId("crop-error")).toHaveTextContent("The photo is too large.");
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByTestId("crop")).toBeNull();
    pictures(false);
    fireEvent.change(pick, { target: { files: [photo] } });
    expect(await screen.findByText("That file could not be read as an image.")).toBeInTheDocument();
  });

  it("[UT-WEB-039] offers another try when the profile cannot be loaded", async () => {
    fakeApi({ "GET /users/me": [[500, null]] });
    await renderPage(Profile);
    expect(await screen.findByRole("alert", undefined, { timeout: 10_000 })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Your profile" })).toBeInTheDocument();
  }, 15_000);
});
