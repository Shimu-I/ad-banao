import { LegalPage } from "@/components/LegalPage";

const items: Array<[string, string]> = [
  [
    "What we keep",
    "Your email address and a scrambled form of your password (we cannot read your password). If you add them: your name, business name, phone number and language. Your brands, products, product photos, the ads you make, and a short log of what you did on the site (such as signing in or creating an ad).",
  ],
  [
    "Why",
    "To let you sign in, to make and save your ads, and to keep the site safe. We do not sell your data and we do not send marketing email.",
  ],
  [
    "Email",
    "When you sign up we email you a 6-digit code to confirm the address is yours, and if you ask to reset your password we email you a link. They are sent through Gmail (a Google service). Those are the only emails we send.",
  ],
  [
    "AI services",
    "To write ad text we may send the product details you typed (name, price, features) to a free AI service (Google Gemini or Groq), which may use what it receives. Your photos are not sent to an AI service. Removing a photo background happens in your own browser. Please do not enter confidential material.",
  ],
  [
    "Where it is stored",
    "On free hosting: the site runs on Render and the database is on Supabase (in Singapore). Your browser keeps one sign-in cookie so you stay signed in.",
  ],
  [
    "Your choices",
    "You can edit your profile and your ads any time. You can download a backup of your brands, products and ads, and delete your account yourself, from your Profile page. Deleting removes your account and everything you made.",
  ],
  [
    "Who runs this",
    "AdBanao is a student project. It is free and is provided as it is, without promises about uptime or about how long data is kept.",
  ],
];

export function Privacy() {
  return (
    <LegalPage
      title="Privacy notice"
      lead="What AdBanao keeps about you, in plain words."
      items={items}
      other={{ href: "/next/terms", label: "Read the Terms" }}
    />
  );
}
