import homeHtml from "@/legacy/home.html?raw";

// The icon drawings are the old page's sprite, reused as they are (like home.css): the part between the first
// <svg ...> tag and its </svg>.
const open = homeHtml.indexOf("<svg");
const icons = homeHtml.slice(homeHtml.indexOf(">", open) + 1, homeHtml.indexOf("</svg>"));

/** The icons the home page uses with <use href="#i-...">, drawn once at the top of the page. */
export const Sprite = () => (
  <svg
    width="0"
    height="0"
    style={{ position: "absolute" }}
    aria-hidden="true"
    focusable="false"
    dangerouslySetInnerHTML={{ __html: icons }}
  />
);
