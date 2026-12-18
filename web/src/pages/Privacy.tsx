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
    "When you sign up we email one 6-digit code to confirm the address is yours, through a mail service (Mailjet). That is the only email we send.",
  ],
  [
    "AI services",
    "To write ad text we may send the product details you typed (name, price, features) to a free AI service (Google Gemini or Groq), which may use what it receives. Your photos are not sent to an AI service. Removing a photo background happens in your own browser. Please do not enter confidential material.",
  ],
  [
    "Where it is stored",
    "On free hosting: the site runs on Render and the database is on Neon. Your browser keeps one sign-in cookie so you stay signed in.",
  ],
  [
    "Your choices",
    "You can edit your profile and your ads any time. To have your account and data removed, ask the person who runs this site.",
  ],
  [
    "Who runs this",
    "AdBanao is a student project. It is free and is provided as it is, without promises about uptime or about how long data is kept.",
  ],
];

export function Privacy() {
  return (
    <main className="mx-auto max-w-2xl px-4 py-12">
      <a href="/next/" className="font-sans text-sm font-semibold text-outline underline">
        AdBanao
      </a>
      <h1 className="mt-4 text-4xl font-semibold">Privacy notice</h1>
      <p className="mt-3 text-fg-soft">What AdBanao keeps about you, in plain words.</p>
      {items.map(([title, text]) => (
        <section key={title} className="mt-8">
          <h2 className="text-xl font-semibold">{title}</h2>
          <p className="mt-2">{text}</p>
        </section>
      ))}
    </main>
  );
}
