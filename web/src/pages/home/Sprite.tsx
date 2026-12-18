/** The icons the home page uses with <use href="#i-...">, drawn once at the top of the page. */
export const Sprite = () => (
  <>
    <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true" focusable="false">
      {" "}
      <defs>
        {" "}
        <symbol id="i-arrow" viewBox="0 0 24 24">
          {" "}
          <path
            d="M5 12h14M13 6l6 6-6 6"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-arrow-thin" viewBox="0 0 24 24">
          {" "}
          <path
            d="M3 12h17M14 6l6 6-6 6"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-play" viewBox="0 0 24 24">
          <path d="M7 5v14l12-7z" fill="currentColor" />
        </symbol>{" "}
        <symbol id="i-check" viewBox="0 0 24 24">
          {" "}
          <path
            d="M5.5 12.5l4.2 4.2L18.8 7.6"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-alert" viewBox="0 0 24 24">
          {" "}
          <path
            d="M12 6.5v7M12 17.2v.3"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.6"
            strokeLinecap="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-flag" viewBox="0 0 24 24">
          {" "}
          <circle cx="12" cy="12" r="9.5" fill="none" stroke="currentColor" strokeWidth="2" />{" "}
          <path
            d="M12 7.5v5.5M12 16.2v.3"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-checkc" viewBox="0 0 24 24">
          {" "}
          <circle cx="12" cy="12" r="9.5" fill="none" stroke="currentColor" strokeWidth="2" />{" "}
          <path
            d="M7.8 12.4l3 3 5.4-6"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-shield-fill" viewBox="0 0 24 24">
          {" "}
          <path d="M12 2.5l8 3v6c0 4.9-3.3 8.7-8 10.2-4.7-1.5-8-5.3-8-10.2v-6z" fill="currentColor" />{" "}
          <path
            d="M8.2 12l2.7 2.7 4.9-5.2"
            fill="none"
            stroke="#fff"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-shield" viewBox="0 0 24 24">
          {" "}
          <path
            d="M12 2.5l8 3v6c0 4.9-3.3 8.7-8 10.2-4.7-1.5-8-5.3-8-10.2v-6z"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />{" "}
          <path
            d="M8.2 12l2.7 2.7 4.9-5.2"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-pencil" viewBox="0 0 24 24">
          {" "}
          <path
            d="M4 20l1-4.2L16.6 4.2a2 2 0 012.8 0l.4.4a2 2 0 010 2.8L8.2 19z M14.5 6.3l3.2 3.2"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
          <path d="M19 18l2 2M17 20l4-4" fill="none" stroke="none" />{" "}
        </symbol>{" "}
        <symbol id="i-export" viewBox="0 0 24 24">
          {" "}
          <path
            d="M12 15V4M8 8l4-4 4 4M5 11v7a2 2 0 002 2h10a2 2 0 002-2v-7"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-globe" viewBox="0 0 24 24">
          {" "}
          <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth="1.5" />{" "}
          <path
            d="M3 12h18M12 3c3.2 3 3.2 15 0 18M12 3c-3.2 3-3.2 15 0 18M5 7.5h14M5 16.5h14"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.3"
            strokeLinecap="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-cube" viewBox="0 0 24 24">
          {" "}
          <path
            d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinejoin="round"
            strokeLinecap="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-sparkle" viewBox="0 0 24 24">
          {" "}
          <path
            d="M10 4l1.8 4.6L16.4 10l-4.6 1.4L10 16l-1.8-4.6L3.6 10l4.6-1.4zM18 14l.9 2.1 2.1.9-2.1.9L18 20l-.9-2.1-2.1-.9 2.1-.9z"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-search" viewBox="0 0 24 24">
          {" "}
          <circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" strokeWidth="1.6" />{" "}
          <path d="M15.5 15.5L21 21" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />{" "}
          <path
            d="M7.8 10.6l2 2 3.2-3.4"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-sun" viewBox="0 0 24 24">
          {" "}
          <circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" strokeWidth="1.6" />{" "}
          <path
            d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M18.7 5.3l-2.1 2.1M7.4 16.6l-2.1 2.1"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-moon" viewBox="0 0 24 24">
          {" "}
          <path
            d="M20 14.5A8 8 0 019.5 4a8 8 0 1010.5 10.5z"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-menu" viewBox="0 0 24 24">
          {" "}
          <path
            d="M4 7h16M4 12h16M4 17h16"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          />{" "}
        </symbol>{" "}
        <symbol id="i-close" viewBox="0 0 24 24">
          {" "}
          <path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />{" "}
        </symbol>{" "}
        <symbol id="i-chev" viewBox="0 0 24 24">
          {" "}
          <path
            d="M6 9l6 6 6-6"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />{" "}
        </symbol>{" "}
        <linearGradient id="gLeafA" x1="0" y1="1" x2="1" y2="0">
          {" "}
          <stop offset="0" style={{ stopColor: "var(--sage-2)" }} />{" "}
          <stop offset="1" style={{ stopColor: "var(--sage)" }} />{" "}
        </linearGradient>{" "}
        <linearGradient id="gLeafB" x1="0" y1="1" x2="1" y2="0">
          {" "}
          <stop offset="0" style={{ stopColor: "#8fb07b" }} /> <stop offset="1" style={{ stopColor: "#c4d8ac" }} />{" "}
        </linearGradient>{" "}
        <linearGradient id="gLeafC" x1="0" y1="1" x2="1" y2="0">
          {" "}
          <stop offset="0" style={{ stopColor: "#5f8f63" }} /> <stop offset="1" style={{ stopColor: "#9dbe86" }} />{" "}
        </linearGradient>{" "}
      </defs>{" "}
    </svg>{" "}
  </>
);
