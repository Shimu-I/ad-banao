import type { Art } from "./components/adArt";

/** One product the visitor can put on the sample ad. */
export interface Example {
  art: Art;
  name: string;
  price: number;
  feature: string;
  photo: string;
  /** The part of the photo that stays in view when it is cropped (CSS object-position). */
  focus: string;
}

export const EXAMPLES = {
  fashion: {
    art: "panjabi",
    name: "Classic Panjabi",
    price: 1299,
    feature: "Premium Cotton",
    photo: "/next/img/9646be80d5.jpg",
    focus: "48% 50%",
  },
  food: {
    art: "cake",
    name: "Berry Cheesecake",
    price: 1450,
    feature: "Fresh Berries",
    photo: "/next/img/472341ffd5.jpg",
    focus: "56% 50%",
  },
  beauty: {
    art: "beauty",
    name: "Rose Body Lotion",
    price: 890,
    feature: "Gentle Daily Care",
    photo: "/next/img/485f188e20.jpg",
    focus: "50% 50%",
  },
  tech: {
    art: "phones",
    name: "Studio Headphones",
    price: 4990,
    feature: "Noise Cancelling",
    photo: "/next/img/60debb24c6.jpg",
    focus: "52% 50%",
  },
} as const satisfies Record<string, Example>;

/** The name of an example. */
export type ExampleKey = keyof typeof EXAMPLES;

export const EXAMPLE_KEYS = Object.keys(EXAMPLES) as ExampleKey[];

const RISKY_CLAIMS = [
  /100\s?%/,
  /১০০\s?%/,
  /guarantee[ds]?/i,
  /গ্যারান্টি/,
  /\bbest in\b/i,
  /world['’]?s (?:best|first|finest)/i,
  /\bno\.?\s?1\b|#1|\bnumber one\b/i,
  /cheapest/i,
  /miracle/i,
  /\bcures?\b/i,
  /risk[- ]free/i,
  /never fails?/i,
];

const COMMON_TYPOS = new Set(
  (
    "premuim premiun cotten cottan quailty qualty gaurantee guarentee definately recieve delievery delivary discout " +
    "comfertable comfotable origional orginal beutiful beautifull handmaid leater lether fabrik collecton availble " +
    "avaliable exclusve limted stylis hanmade organc chesecake"
  ).split(" "),
);

const BANGLA_DIGITS = "০১২৩৪৫৬৭৮৯";

/** Reads a price as people type it ("1,299", "৳ 1299", "১২৯৯"); NaN when it is not a number. */
export function parsePrice(text: string): number {
  const digits = text.replace(/[০-৯]/g, (digit) => String(BANGLA_DIGITS.indexOf(digit))).replace(/৳|tk\.?|[,\s]/gi, "");
  return /^(?:\d+(?:\.\d+)?|\.\d+)$/.test(digits) ? Number(digits) : Number.NaN;
}

/** A price as the ad shows it, such as "৳1,299". */
export const taka = (amount: number): string => `৳${amount.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;

/** What the visitor typed into the sample ad. It never leaves the browser. */
export interface AdDemo {
  art: Art;
  name: string;
  feature: string;
  /** The price in the product details. */
  price: string;
  /** The price for the ad, as typed in its box. */
  adPrice: string;
  /** The words on the ad's price tag. */
  priceTag: string;
  slider: { value: number; max: number };
  /** "Generate Ad" is working. */
  busy: boolean;
  /** "Generate Ad" ran since the last change. */
  generated: boolean;
}

/** A change to the sample ad. */
export type AdDemoAction =
  | { type: "name" | "feature" | "price" | "adPrice" | "priceTag"; value: string }
  | { type: "slide"; value: number }
  | { type: "example"; key: ExampleKey }
  | { type: "generate" | "generated" };

function sliderAt(value: number) {
  return { value, max: Math.max(1500, Math.ceil((value * 1.15) / 100) * 100) };
}

/** The sample ad of one example, as it looks before the visitor changes it. */
export function demoOf(key: ExampleKey): AdDemo {
  const { art, name, feature, price } = EXAMPLES[key];
  return {
    art,
    name,
    feature,
    price: String(price),
    adPrice: String(price),
    priceTag: taka(price),
    slider: sliderAt(price),
    busy: false,
    generated: false,
  };
}

/** Applies one change. The price box, the slider and the price tag on the ad always follow each other. */
export function adDemoReducer(state: AdDemo, action: AdDemoAction): AdDemo {
  switch (action.type) {
    case "example":
      return demoOf(action.key);
    case "generate":
      return { ...state, busy: true };
    case "generated":
      return { ...state, busy: false, generated: true };
    case "name":
    case "feature":
    case "price":
      return { ...state, [action.type]: action.value, generated: false };
    case "slide":
      return {
        ...state,
        adPrice: String(action.value),
        priceTag: taka(action.value),
        slider: { ...state.slider, value: action.value },
        generated: false,
      };
    case "adPrice": {
      const amount = parsePrice(action.value);
      const known = amount > 0;
      return {
        ...state,
        adPrice: action.value,
        priceTag: known ? taka(amount) : "৳—",
        slider: known ? sliderAt(amount) : state.slider,
        generated: false,
      };
    }
    case "priceTag": {
      const amount = parsePrice(action.value);
      const known = amount > 0;
      return {
        ...state,
        priceTag: action.value,
        adPrice: known ? String(amount) : state.adPrice,
        slider: known ? sliderAt(amount) : state.slider,
        generated: false,
      };
    }
  }
}

/** Which product detail is still missing, or null when an ad can be made. */
export function missingDetail({ name, price }: AdDemo): "name" | "price" | null {
  if (!name.trim()) return "name";
  return parsePrice(price) > 0 ? null : "price";
}

/** Whether the ad's price matches the details and its words hold no risky claim or common typo. */
export function looksRight({ name, feature, price, priceTag }: AdDemo): boolean {
  const words = `${name}\n${feature}`;
  return (
    parsePrice(priceTag) === parsePrice(price) &&
    !RISKY_CLAIMS.some((claim) => claim.test(words)) &&
    !words.split(/[^A-Za-z]+/).some((word) => COMMON_TYPOS.has(word.toLowerCase()))
  );
}

/** The step of "How it works" the sample ad has reached, counted from 0. */
export function stepReached(state: AdDemo): number {
  if (missingDetail(state)) return 0;
  return state.generated && looksRight(state) ? 3 : 2;
}
