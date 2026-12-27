/* The drawn products of the home page's sample ad, and the leaves behind it (the same drawings as the old page). */
import type { ReactElement } from "react";

export type Art = "panjabi" | "cake" | "beauty" | "phones";

const diamonds = (x: number, y0: number, n: number, st: number, c: string) =>
  Array.from({ length: n }, (_, i) => (
    <path key={i} d={`M${String(x)} ${String(y0 + i * st - 4)}l3 4-3 4-3-4z`} fill={c} />
  ));

const leaf = (px: number, py: number, a: number, k: number, c: string) => (
  <g transform={`translate(${String(px)} ${String(py)}) rotate(${String(a)}) scale(${String(k)})`}>
    <path d="M0 0C6-10 20-12 30 0C20 12 6 10 0 0Z" fill={c} />
  </g>
);
const branch = (x: number, y: number, r: number, s: number, c: string) => (
  <g transform={`translate(${String(x)} ${String(y)}) rotate(${String(r)}) scale(${String(s)})`} opacity=".7">
    <path d="M0 0C6-30 22-60 50-90" fill="none" stroke={c} strokeWidth="2.4" strokeLinecap="round" />
    {leaf(6, -24, -150, 1, c)}
    {leaf(8, -24, -20, 1, c)}
    {leaf(18, -48, -160, 1.1, c)}
    {leaf(20, -48, -30, 1.1, c)}
    {leaf(34, -70, -165, 1, c)}
    {leaf(36, -70, -40, 1, c)}
    {leaf(50, -90, -70, 1.1, c)}
  </g>
);

const PRODUCT: Record<Art, ReactElement> = {
  panjabi: (
    <>
      <path d="M100 24V13a7 7 0 1 1 7 7" fill="none" stroke="#8C7550" strokeWidth="3" strokeLinecap="round" />
      <path
        d="M100 24L16 63Q10 67 18 68H182Q190 67 184 63Z"
        fill="none"
        stroke="#B99B6B"
        strokeWidth="4"
        strokeLinejoin="round"
      />
      <g transform="rotate(2 100 150)">
        <path
          d="M50 66L82 58Q100 74 118 58L150 66L194 172L170 186L152 152L148 254Q100 266 52 254L48 152L30 186L6 172Z"
          fill="#2E5B40"
          stroke="#1F4430"
          strokeWidth="2"
          strokeLinejoin="round"
        />
        <path d="M100 68L150 66L194 172L170 186L152 152L148 254Q124 260 100 262Z" fill="#000" opacity=".1" />
        <path d="M82 58Q100 76 118 58V72Q100 90 82 72Z" fill="#24503A" stroke="#1F4430" strokeWidth="1.5" />
        <rect x="82" y="72" width="36" height="124" fill="#27513A" />
        <path d="M92 74V196M108 74V196" stroke="#C5D6AE" strokeWidth="1.3" />
        {diamonds(87, 86, 8, 14, "#C5D6AE")}
        {diamonds(100, 86, 8, 14, "#C5D6AE")}
        {diamonds(113, 86, 8, 14, "#C5D6AE")}
        <path d="M58 102h22v28H58z" fill="none" stroke="#3E7455" strokeWidth="2" />
        <path d="M10 170L32 184M190 170L168 184" stroke="#3E7455" strokeWidth="2" strokeLinecap="round" />
        <path
          d="M64 152Q70 202 66 252M136 152Q130 202 134 252"
          stroke="#000"
          opacity=".08"
          strokeWidth="3"
          fill="none"
        />
      </g>
    </>
  ),
  cake: (
    <>
      <g transform="translate(0 8)">
        <ellipse cx="100" cy="222" rx="94" ry="17" fill="#EDE7DA" stroke="#CFC6B3" strokeWidth="2" />
        <ellipse cx="100" cy="220" rx="70" ry="10" fill="#D9D1C0" />
        <path d="M34 150V204Q100 222 166 204V150Z" fill="#6A432E" />
        <path d="M34 112V156Q100 172 166 156V112Z" fill="#F5E9CC" />
        <path d="M34 112V124Q100 140 166 124V112Z" fill="#E9D8AE" opacity=".6" />
        <ellipse cx="100" cy="112" rx="66" ry="16" fill="#FBF3DD" />
        <path
          d="M36 114Q42 140 50 120Q56 146 66 124Q74 118 80 126Q90 118 100 124Q112 118 120 126Q132 136 140 122Q150 150 158 122Q162 118 164 114Q140 134 100 134Q60 134 36 114Z"
          fill="#B3243D"
          opacity=".8"
        />
        <circle cx="70" cy="102" r="11" fill="#C8344A" />
        <circle cx="130" cy="104" r="11" fill="#C8344A" />
        <circle cx="100" cy="94" r="11" fill="#D9485D" />
        <circle cx="87" cy="106" r="9" fill="#A81F3B" />
        <circle cx="114" cy="108" r="9" fill="#A81F3B" />
        <circle cx="56" cy="110" r="8" fill="#3B4C8F" />
        <circle cx="146" cy="108" r="8" fill="#3B4C8F" />
        <circle cx="100" cy="110" r="8" fill="#44579C" />
        <g fill="#F5E5B8">
          <circle cx="66" cy="100" r="1.3" />
          <circle cx="74" cy="104" r="1.3" />
          <circle cx="126" cy="102" r="1.3" />
          <circle cx="134" cy="106" r="1.3" />
          <circle cx="97" cy="92" r="1.3" />
          <circle cx="104" cy="96" r="1.3" />
        </g>
        <path d="M94 82c6-10 16-10 22 0c-8 4-14 4-22 0z" fill="#4F8A4A" />
      </g>
    </>
  ),
  beauty: (
    <>
      <g>
        <path d="M150 218C140 170 146 120 168 78" fill="none" stroke="#5E8F55" strokeWidth="3" strokeLinecap="round" />
        <path d="M152 190c-22-4-30-22-26-40c20 4 30 20 26 40z" fill="#7FA866" />
        <path d="M158 150c22-6 30-26 24-44c-20 6-28 24-24 44z" fill="#8FB77A" />
        <path d="M164 112c-18-8-22-26-14-40c16 8 20 24 14 40z" fill="#6E9A5C" />
        <rect x="-40" y="214" width="280" height="60" fill="#E7DBC5" />
        <ellipse cx="96" cy="216" rx="80" ry="8" fill="#000" opacity=".08" />
        <rect x="62" y="98" width="46" height="118" rx="12" fill="#F2C4A4" />
        <rect x="68" y="106" width="8" height="100" rx="4" fill="#fff" opacity=".35" />
        <rect x="78" y="80" width="14" height="20" fill="#F7EFE2" />
        <rect x="70" y="64" width="30" height="10" rx="4" fill="#F7EFE2" />
        <rect x="96" y="66" width="22" height="6" rx="3" fill="#F7EFE2" />
        <rect x="68" y="142" width="34" height="40" rx="4" fill="#FBF4E8" />
        <g fill="#C9A98A">
          <rect x="73" y="150" width="24" height="3" />
          <rect x="73" y="158" width="18" height="3" />
          <rect x="73" y="166" width="22" height="3" />
        </g>
        <rect x="118" y="154" width="40" height="62" rx="9" fill="#E8B58F" />
        <rect x="124" y="142" width="28" height="14" rx="3" fill="#F7EFE2" />
        <rect x="124" y="170" width="28" height="20" rx="3" fill="#FBF4E8" />
        <rect x="14" y="188" width="46" height="28" rx="6" fill="#E6D2B6" />
        <rect x="12" y="178" width="50" height="12" rx="4" fill="#F7EFE2" />
      </g>
    </>
  ),
  phones: (
    <>
      <g transform="translate(0 18)">
        <ellipse cx="100" cy="216" rx="80" ry="10" fill="#000" opacity=".12" />
        <path d="M34 152C34 54 166 54 166 152" fill="none" stroke="#262A33" strokeWidth="14" strokeLinecap="round" />
        <path
          d="M44 142C46 70 154 70 156 142"
          fill="none"
          stroke="#454B58"
          strokeWidth="3"
          strokeLinecap="round"
          opacity=".7"
        />
        <rect x="14" y="122" width="40" height="86" rx="20" fill="#2B2F38" />
        <rect x="40" y="130" width="20" height="70" rx="10" fill="#1B1D23" />
        <rect x="146" y="122" width="40" height="86" rx="20" fill="#2B2F38" />
        <rect x="140" y="130" width="20" height="70" rx="10" fill="#1B1D23" />
        <path d="M24 142v38M176 142v38" stroke="#4A5060" strokeWidth="3" strokeLinecap="round" />
      </g>
    </>
  ),
};
const LEAF_COLOR: Record<Art, string> = { panjabi: "#7E9763", cake: "#8CA36A", beauty: "#7FA866", phones: "#8FA0A8" };

/** The two branches in the corners of the sample ad. */
export const AdLeaves = ({ art }: { art: Art }) => (
  <>
    {branch(280, 78, -8, 1.1, LEAF_COLOR[art])}
    {branch(18, 312, -2, 1, LEAF_COLOR[art])}
  </>
);

/** The product drawing of the sample ad. */
export const AdArt = ({ art }: { art: Art }) => (
  <svg
    viewBox="0 0 200 260"
    preserveAspectRatio="xMaxYMax meet"
    style={{ width: "100%", height: "100%", display: "block" }}
  >
    {PRODUCT[art]}
  </svg>
);
