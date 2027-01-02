import type { Answer } from "@/shared/testing/renderPage";

import type { Ad, AdVersion, Verification } from "../api";

/** An ad as the API returns it. */
export const AD: Ad = {
  id: 5,
  product_id: 7,
  product_name: "Mustard oil",
  status: "draft",
  headline: "Pure taste of home",
  tagline: null,
  cta: "Order now",
  description: null,
  language: "en",
  size: "fb",
  template: "forest",
  background: null,
  cutout: false,
  layout: null,
  post: null,
  copy_source: "basic",
  image_url: "/api/v1/ads/5/image",
  approved: false,
  created_at: "2026-12-01T06:00:00Z",
  updated_at: "2026-12-02T06:00:00Z",
};

/** The ad once it is approved. */
export const APPROVED: Ad = { ...AD, status: "approved", approved: true };

/** The product of the ad. */
export const OIL = {
  id: 7,
  brand_id: 1,
  name: "Mustard oil",
  price: "1285.00",
  currency: "BDT",
  unit: "500 g",
  key_features: ["Cold pressed"],
  is_archived: false,
};

/** One version of the ad. */
export const version = (version_no: number, more: Partial<AdVersion> = {}): AdVersion => ({
  version_no,
  headline: `Words ${String(version_no)}`,
  size: "fb",
  copy_source: "basic",
  current: false,
  approved: false,
  approved_at: null,
  created_at: "2026-12-01T06:00:00Z",
  ...more,
});

const check = (
  module: string,
  result = "verified",
  message = `${module} is fine`,
  suggestion: string | null = null,
) => ({
  module,
  result,
  severity: null,
  message,
  suggestion,
  evidence: null,
  rule: `${module}_rule`,
  blocking: true,
  fixable: false,
  code: null,
  values: null,
});

/** A check run that found nothing. */
export const PASSED: Verification = {
  ad_id: 5,
  result: "verified",
  current: true,
  checked_at: "2026-12-02T06:00:00Z",
  checks: ["price", "claims", "brand", "integrity"].map((module) => check(module)),
  not_checked: ["Reading the words back is not built yet."],
  can_ask_ai: false,
};

/** A check run after the price of the product changed. */
export const WRONG_PRICE: Verification = {
  ...PASSED,
  result: "issue_found",
  checks: [check("price", "issue_found", "The product now costs 300.", "Create the ad again.")],
};

/** One page of a list. */
export const page = (items: object[], next_cursor: string | null = null): Answer => [200, { items, next_cursor }];
