import { LegalPage } from "@/components/LegalPage";

const items: Array<[string, string]> = [
  [
    "What AdBanao is",
    "AdBanao is a free student project that helps small businesses make product ads and check them for wrong prices, risky claims and spelling mistakes before they are shared. It is provided as it is, without promises about uptime, features or how long your data is kept.",
  ],
  [
    "Your account",
    "Use your own email address and keep your password to yourself. You are responsible for what is done with your account. Please tell the person who runs the site if you think someone else has used it.",
  ],
  [
    "What you put in",
    "Only add photos, logos, names and words that you have the right to use. Please do not add anything illegal, abusive, misleading or confidential, and do not enter other people's private details.",
  ],
  [
    "Your ads",
    "The ads you make are yours. The checks and the suggested text are only help. Machine-written text can be wrong, and the checks can miss things, so you must read every ad yourself and you are responsible for what you publish.",
  ],
  [
    "Using the site fairly",
    "Do not try to break the site, get into other people's accounts, send automated bulk requests, or use it to harm anyone. We may remove content or suspend an account that does.",
  ],
  [
    "Free services we rely on",
    "AdBanao runs on free hosting, a free database, a mail service and free AI services. If one of them changes or stops, parts of AdBanao may change or stop too.",
  ],
  [
    "No guarantee",
    "To the extent the law allows, AdBanao and the people who made it are not responsible for lost data, lost sales or any other loss that comes from using the site. This page is written in plain words for a student project and is not legal advice.",
  ],
  [
    "Privacy and changes",
    "What we keep about you is explained in the Privacy notice. We may update these terms; the newest version is always on this page.",
  ],
];

export function Terms() {
  return (
    <LegalPage
      title="Terms of use"
      lead="The simple rules for using AdBanao, in plain words."
      items={items}
      other={{ href: "/next/privacy", label: "Read the Privacy notice" }}
    />
  );
}
