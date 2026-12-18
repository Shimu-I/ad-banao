/* oxlint-disable */
// @ts-nocheck
/* The behaviour of the old home page (frontend/index.html), copied unchanged: the editable demo,
   checks, language and theme switches, sign-in screen and avatar menu. It works on the markup in
   home.html by element id. It is replaced section by section when each part moves to React. */
import { showNavAvatar } from "./pages/adsApi";
export function runLegacyHome(): void {
  {
    // A refresh always starts at the top (the hero), not where the page was scrolled before or at an old #section.
    try {
      history.scrollRestoration = "manual";
    } catch (e) {}
    if (location.hash && location.hash !== "#signin" && location.hash !== "#signup") {
      try {
        history.replaceState(null, "", location.pathname + location.search);
      } catch (e) {}
    }
    if (location.hash !== "#signin" && location.hash !== "#signup") window.scrollTo(0, 0);

    (() => {
      "use strict";
      const $ = (s, r = document) => r.querySelector(s);
      const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
      const wait = (ms) => new Promise((r) => setTimeout(r, ms));
      const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
      const store = {
        get(k) {
          try {
            return localStorage.getItem(k);
          } catch (e) {
            return null;
          }
        },
        set(k, v) {
          try {
            localStorage.setItem(k, v);
          } catch (e) {
            /* storage unavailable */
          }
        },
      };

      /* ---------------- Copy (English / Bangla) ---------------- */
      const I18N = {
        en: {
          "nav.how": "How it works",
          "nav.features": "Features",
          "nav.examples": "Examples",
          "nav.faq": "FAQ",
          signin: "Sign in",
          getStarted: "Get Started",
          startFree: "Start free",
          dash: "Dashboard",
          "aria.lang": "Switch language",
          "aria.theme": "Switch between light and dark",
          "aria.menu": "Open menu",
          "eyebrow.create": "Your ideas, beautifully advertised.",
          h1: "From product details to ads that stand out.",
          lede: "Bring your product information to life with eye-catching advertisements. Create, customize, and review every detail before publishing.",
          trySample: "Make your ad now",
          seeHow: "See How It Works",
          note: "Create. Check. Correct. Approve.",
          "f.title": "Product Details",
          "f.name": "Product Name",
          "f.price": "Price (৳)",
          "f.feature": "Key Feature",
          "f.adprice": "Ad Price",
          "f.check": "Generate Ad",
          "f.checking": "Generating…",
          "st.issue1": "1 thing to fix before you approve",
          "st.issueN": "{n} things to fix before you approve",
          "st.approved": "Approved. Copy the ad text to share it.",
          details: "Details",
          hide: "Hide details",
          approveBtn: "Approve",
          approvedBtn: "Approved",
          copy: "Copy ad text",
          copied: "Ad text copied.",
          copyFail: "Copy isn’t available here. Select the text on the ad and copy it.",
          needCheck: "Click Generate Ad before approving.",
          "c.name.none": "Add a product name.",
          "c.price.ok": "Price matches your details",
          "c.price.bad": "The ad shows ৳{ad} but your details say ৳{form}.",
          "c.price.fix": "Use ৳{form}",
          "c.price.none": "Enter a price above ৳0 in your product details.",
          "c.price.adbad": "The price on the ad isn’t a number.",
          "c.claims.ok": "No risky claims found.",
          "c.claims.bad": "“{w}” is a claim you may need to prove.",
          "c.claims.fix": "Remove",
          "c.spell.ok": "No spelling mistakes found.",
          "c.spell.bad": "“{w}” may be a typo. Did you mean “{s}”?",
          "c.spell.fix": "Fix",
          "feat.eyebrow": "Features",
          "feat.title": "Everything you need before you publish",
          "feat.sub": "Four checks that keep your ads accurate and ready to share.",
          "fb1.t": "Verify your ads",
          "fb1.d": "Catch mistakes in prices, claims and more.",
          "fb1.tag": "✔ ৳1,299 matches",
          "fb2.t": "Edit with ease",
          "fb2.d": "Make changes and check again instantly.",
          "fb2.tag": "✎ Edit · re-check",
          "fb3.t": "Export confidently",
          "fb3.d": "Download or share your approved ad.",
          "fb3.tag": "⇧ Export ad",
          "fb4.t": "Support Bangla & English",
          "fb4.d": "Create ads in the language you prefer.",
          "fb4.tag": "বাংলা ⇄ English",
          "fd1.a": "Price ৳1,299",
          "fd1.as": "Matches",
          "fd1.b": "Phone number",
          "fd1.bs": "Missing",
          "fd2.l": "Price",
          "fd2.v0": "৳1,299",
          "fd2.v1": "৳1,199",
          "fd2.h": "Change any detail",
          "fd2.r": "Re-checking…",
          "fd2.ok": "✔ Checked again",
          "fd3.l": "Format",
          "fd3.ok": "✔ Ready to share",
          "ex.try": "Try this example",
          "ex.cursor": "Try it",
          "ex.sample": "Sample ad",
          "ex.idx": "Categories",
          "ex.d.fashion": "Festive wear, everyday styles and seasonal drops, shown the way shoppers want to see them.",
          "ex.d.food": "Cakes, bakes and menus that look as good as they taste, ready to share in minutes.",
          "ex.d.beauty": "Skincare and self-care, presented in a clean and trustworthy light.",
          "ex.d.tech": "Gadgets and accessories with clear details and honest prices.",
          "how.eyebrow": "How it works",
          "how.title": "A simple workflow",
          "how.sub": "From product details to a verified ad, in just a few steps.",
          "s1.t": "1. Add Your Product",
          "s1.d": "Enter your product name, price and key feature.",
          "s2.t": "2. Create Your Ad",
          "s2.d": "Get an ad you can edit as you type.",
          "s3.t": "3. Check for Issues",
          "s3.d": "Verify prices, claims and spelling.",
          "s4.t": "4. Approve & Export",
          "s4.d": "Copy your approved ad text and share it with confidence.",
          "ex.eyebrow": "Explore examples",
          "ex.title": "Perfect for every business",
          "ex.fashion": "Fashion & Clothing",
          "ex.food": "Food & Bakery",
          "ex.beauty": "Beauty & Care",
          "ex.tech": "Electronics & Gadgets",
          "bn.t": "Helpful checks. Honest results.",
          "bn.d": "AdBanao helps you notice problems before your ad goes live.",
          learn: "Learn More",
          "faq.eyebrow": "FAQ",
          "faq.title": "Questions",
          q1: "Does AdBanao publish my ad?",
          a1: "No. AdBanao prepares the ad and checks it. You approve it, then copy the text and post it yourself.",
          q2: "What does the check cover?",
          a2: "It compares the price on the ad with your product details, looks for claims that need proof, and spots common spelling mistakes.",
          q3: "Can I change the text on the ad?",
          a3: "Yes. Click the name, feature or price on the ad and type. Checks run again straight away.",
          q4: "Does it work in Bangla?",
          a4: "The whole page switches between English and Bangla. The spelling check covers English words only for now.",
          "cta.eyebrow": "Ready to get started?",
          "cta.title": "Make your next ad with confidence.",
          "cta.btn": "Try AdBanao Free",
          foot: "AdBanao is in development. Accounts are real. The ad creation page is a prototype, so nothing you type there is saved or sent.",
          "toast.signin": "Sign in isn’t connected in this demo.",
        },
        bn: {
          "nav.how": "কীভাবে কাজ করে",
          "nav.features": "ফিচার",
          "nav.examples": "উদাহরণ",
          "nav.faq": "প্রশ্নোত্তর",
          signin: "সাইন ইন",
          getStarted: "শুরু করুন",
          startFree: "বিনামূল্যে শুরু",
          dash: "ড্যাশবোর্ড",
          "aria.lang": "ভাষা বদলান",
          "aria.theme": "লাইট ও ডার্ক মোড বদলান",
          "aria.menu": "মেনু খুলুন",
          "eyebrow.create": "আপনার আইডিয়াগুলোকে দিন আকর্ষণীয় বিজ্ঞাপনের রূপ।",
          h1: "পণ্যের তথ্য থেকে তৈরি করুন নজরকাড়া বিজ্ঞাপন, যা সহজেই সবার দৃষ্টি আকর্ষণ করবে।",
          lede: "আপনার পণ্যের তথ্যকে রূপ দিন দৃষ্টিনন্দন বিজ্ঞাপনে। বিজ্ঞাপন তৈরি করুন, নিজের মতো সাজান এবং প্রকাশ করার আগে প্রতিটি বিষয় যাচাই করে নিন।",
          trySample: "এখনই আপনার বিজ্ঞাপন তৈরি করুন",
          seeHow: "কীভাবে কাজ করে দেখুন",
          note: "তৈরি করুন। যাচাই করুন। ঠিক করুন। অনুমোদন করুন।",
          "f.title": "পণ্যের তথ্য",
          "f.name": "পণ্যের নাম",
          "f.price": "দাম (৳)",
          "f.feature": "মূল বৈশিষ্ট্য",
          "f.adprice": "বিজ্ঞাপনের দাম",
          "f.check": "বিজ্ঞাপন তৈরি করুন",
          "f.checking": "তৈরি হচ্ছে…",
          "st.issue1": "অনুমোদনের আগে ১টি বিষয় ঠিক করুন",
          "st.issueN": "অনুমোদনের আগে {n}টি বিষয় ঠিক করুন",
          "st.approved": "অনুমোদিত। শেয়ার করতে বিজ্ঞাপনের লেখা কপি করুন।",
          details: "বিস্তারিত",
          hide: "বিস্তারিত লুকান",
          approveBtn: "অনুমোদন করুন",
          approvedBtn: "অনুমোদিত",
          copy: "লেখা কপি করুন",
          copied: "বিজ্ঞাপনের লেখা কপি হয়েছে।",
          copyFail: "এখানে কপি করা যাচ্ছে না। বিজ্ঞাপনের লেখা নির্বাচন করে কপি করুন।",
          needCheck: "অনুমোদনের আগে “বিজ্ঞাপন তৈরি করুন” চাপুন।",
          "c.name.none": "পণ্যের নাম লিখুন।",
          "c.price.ok": "দাম আপনার তথ্যের সাথে মিলেছে",
          "c.price.bad": "বিজ্ঞাপনে ৳{ad} দেখাচ্ছে, কিন্তু আপনার তথ্যে আছে ৳{form}।",
          "c.price.fix": "৳{form} ব্যবহার করুন",
          "c.price.none": "পণ্যের তথ্যে ০ টাকার বেশি দাম লিখুন।",
          "c.price.adbad": "বিজ্ঞাপনের দামটি সংখ্যা নয়।",
          "c.claims.ok": "ঝুঁকিপূর্ণ কোনো দাবি পাওয়া যায়নি।",
          "c.claims.bad": "“{w}” এমন একটি দাবি, যা প্রমাণ করতে হতে পারে।",
          "c.claims.fix": "সরান",
          "c.spell.ok": "বানানে কোনো ভুল পাওয়া যায়নি।",
          "c.spell.bad": "“{w}” ভুল হতে পারে। আপনি কি “{s}” বোঝাতে চেয়েছেন?",
          "c.spell.fix": "ঠিক করুন",
          "feat.eyebrow": "বৈশিষ্ট্য",
          "feat.title": "প্রকাশের আগে যা যা দরকার",
          "feat.sub": "চারটি যাচাই, যা আপনার বিজ্ঞাপনকে নির্ভুল ও শেয়ারের জন্য প্রস্তুত রাখে।",
          "fb1.t": "বিজ্ঞাপন যাচাই করুন",
          "fb1.d": "দাম, দাবি ও আরও অনেক কিছুর ভুল ধরুন।",
          "fb1.tag": "✔ ৳১,২৯৯ মিলেছে",
          "fb2.t": "সহজে সম্পাদনা",
          "fb2.d": "বদলান, আর সাথে সাথে আবার যাচাই করুন।",
          "fb2.tag": "✎ সম্পাদনা · আবার যাচাই",
          "fb3.t": "নিশ্চিন্তে এক্সপোর্ট",
          "fb3.d": "অনুমোদিত বিজ্ঞাপন ডাউনলোড বা শেয়ার করুন।",
          "fb3.tag": "⇧ এক্সপোর্ট",
          "fb4.t": "বাংলা ও ইংরেজি সমর্থন",
          "fb4.d": "পছন্দের ভাষায় বিজ্ঞাপন তৈরি করুন।",
          "fb4.tag": "বাংলা ⇄ English",
          "fd1.a": "দাম ৳১,২৯৯",
          "fd1.as": "মিলেছে",
          "fd1.b": "ফোন নম্বর",
          "fd1.bs": "নেই",
          "fd2.l": "দাম",
          "fd2.v0": "৳১,২৯৯",
          "fd2.v1": "৳১,১৯৯",
          "fd2.h": "যেকোনো তথ্য বদলান",
          "fd2.r": "আবার যাচাই হচ্ছে…",
          "fd2.ok": "✔ আবার যাচাই হয়েছে",
          "fd3.l": "ফরম্যাট",
          "fd3.ok": "✔ শেয়ারের জন্য প্রস্তুত",
          "ex.try": "এই উদাহরণ চেষ্টা করুন",
          "ex.cursor": "চেষ্টা করুন",
          "ex.sample": "নমুনা বিজ্ঞাপন",
          "ex.idx": "ক্যাটাগরি",
          "ex.d.fashion": "উৎসবের পোশাক, দৈনন্দিন স্টাইল ও নতুন কালেকশন—ক্রেতারা যেভাবে দেখতে চান সেভাবেই।",
          "ex.d.food": "কেক, বেকারি ও মেনু—দেখতে যেমন সুন্দর, কয়েক মিনিটেই শেয়ার করার মতো তৈরি।",
          "ex.d.beauty": "স্কিনকেয়ার ও সেলফ-কেয়ার, পরিচ্ছন্ন ও বিশ্বাসযোগ্যভাবে উপস্থাপিত।",
          "ex.d.tech": "গ্যাজেট ও অ্যাকসেসরিজ—স্পষ্ট তথ্য ও সৎ দামসহ।",
          "how.eyebrow": "কীভাবে কাজ করে",
          "how.title": "একটি সহজ ধাপ",
          "how.sub": "পণ্যের তথ্য থেকে যাচাই করা বিজ্ঞাপন, মাত্র কয়েক ধাপে।",
          "s1.t": "১. পণ্য যোগ করুন",
          "s1.d": "পণ্যের নাম, দাম ও মূল বৈশিষ্ট্য লিখুন।",
          "s2.t": "২. বিজ্ঞাপন তৈরি করুন",
          "s2.d": "লেখার সাথে সাথে সম্পাদনার উপযোগী বিজ্ঞাপন পান।",
          "s3.t": "৩. সমস্যা যাচাই করুন",
          "s3.d": "দাম, দাবি ও বানান যাচাই করুন।",
          "s4.t": "৪. অনুমোদন ও এক্সপোর্ট",
          "s4.d": "অনুমোদিত লেখা কপি করে নিশ্চিন্তে শেয়ার করুন।",
          "ex.eyebrow": "উদাহরণ দেখুন",
          "ex.title": "প্রতিটি ব্যবসার জন্য",
          "ex.fashion": "ফ্যাশন ও পোশাক",
          "ex.food": "খাবার ও বেকারি",
          "ex.beauty": "রূপচর্চা ও যত্ন",
          "ex.tech": "ইলেকট্রনিক্স ও গ্যাজেট",
          "bn.t": "সহায়ক যাচাই। সৎ ফলাফল।",
          "bn.d": "বিজ্ঞাপন প্রকাশের আগেই সমস্যা ধরতে অ্যাডবানাও আপনাকে সাহায্য করে।",
          learn: "আরও জানুন",
          "faq.eyebrow": "সাধারণ জিজ্ঞাসা",
          "faq.title": "প্রশ্নোত্তর",
          q1: "অ্যাডবানাও কি আমার বিজ্ঞাপন প্রকাশ করে?",
          a1: "না। অ্যাডবানাও বিজ্ঞাপন তৈরি ও যাচাই করে। আপনি অনুমোদন দিয়ে লেখাটি কপি করে নিজে পোস্ট করবেন।",
          q2: "যাচাইয়ে কী কী দেখা হয়?",
          a2: "বিজ্ঞাপনের দাম আপনার তথ্যের সাথে মেলানো হয়, প্রমাণ দরকার এমন দাবি খোঁজা হয়, আর সাধারণ বানান ভুল ধরা হয়।",
          q3: "বিজ্ঞাপনের লেখা কি বদলানো যায়?",
          a3: "হ্যাঁ। বিজ্ঞাপনে নাম, বৈশিষ্ট্য বা দামে ক্লিক করে লিখুন। যাচাই সাথে সাথে আবার চলে।",
          q4: "বাংলায় কি কাজ করে?",
          a4: "পুরো পেজ ইংরেজি ও বাংলার মধ্যে বদলানো যায়। বানান যাচাই এখন শুধু ইংরেজি শব্দের জন্য।",
          "cta.eyebrow": "শুরু করতে প্রস্তুত?",
          "cta.title": "আপনার পরের বিজ্ঞাপন বানান নিশ্চিন্তে।",
          "cta.btn": "অ্যাডবানাও বিনামূল্যে ব্যবহার করুন",
          foot: "অ্যাডবানাও তৈরির কাজ চলছে। অ্যাকাউন্ট আসল। বিজ্ঞাপন তৈরির পাতাটি প্রোটোটাইপ, তাই সেখানে যা লিখবেন তা সংরক্ষণ বা পাঠানো হয় না।",
          "toast.signin": "এই ডেমোতে সাইন ইন সংযুক্ত নেই।",
        },
      };
      let lang = store.get("adbanao-lang") === "bn" ? "bn" : "en";
      const t = (k, v) => {
        let s = (I18N[lang] && I18N[lang][k]) ?? I18N.en[k] ?? k;
        if (v) for (const [a, b] of Object.entries(v)) s = s.split("{" + a + "}").join(b);
        return s;
      };

      /* ---------------- Product art (frame 200 x 260) ---------------- */
      const diamonds = (x, y0, n, st, c) =>
        Array.from({ length: n }, (_, i) => `<path d="M${x} ${y0 + i * st - 4}l3 4-3 4-3-4z" fill="${c}"/>`).join("");
      const branch = (x, y, r, s, c) => {
        const L = (px, py, a, k) =>
          `<g transform="translate(${px} ${py}) rotate(${a}) scale(${k})"><path d="M0 0C6-10 20-12 30 0C20 12 6 10 0 0Z" fill="${c}"/></g>`;
        return (
          `<g transform="translate(${x} ${y}) rotate(${r}) scale(${s})" opacity=".7"><path d="M0 0C6-30 22-60 50-90" fill="none" stroke="${c}" stroke-width="2.4" stroke-linecap="round"/>` +
          `${L(6, -24, -150, 1)}${L(8, -24, -20, 1)}${L(18, -48, -160, 1.1)}${L(20, -48, -30, 1.1)}${L(34, -70, -165, 1)}${L(36, -70, -40, 1)}${L(50, -90, -70, 1.1)}</g>`
        );
      };
      const PRODUCT = {
        panjabi: () => `
      <path d="M100 24V13a7 7 0 1 1 7 7" fill="none" stroke="#8C7550" stroke-width="3" stroke-linecap="round"/>
      <path d="M100 24L16 63Q10 67 18 68H182Q190 67 184 63Z" fill="none" stroke="#B99B6B" stroke-width="4" stroke-linejoin="round"/>
      <g transform="rotate(2 100 150)">
        <path d="M50 66L82 58Q100 74 118 58L150 66L194 172L170 186L152 152L148 254Q100 266 52 254L48 152L30 186L6 172Z" fill="#2E5B40" stroke="#1F4430" stroke-width="2" stroke-linejoin="round"/>
        <path d="M100 68L150 66L194 172L170 186L152 152L148 254Q124 260 100 262Z" fill="#000" opacity=".1"/>
        <path d="M82 58Q100 76 118 58V72Q100 90 82 72Z" fill="#24503A" stroke="#1F4430" stroke-width="1.5"/>
        <rect x="82" y="72" width="36" height="124" fill="#27513A"/>
        <path d="M92 74V196M108 74V196" stroke="#C5D6AE" stroke-width="1.3"/>
        ${diamonds(87, 86, 8, 14, "#C5D6AE")}${diamonds(100, 86, 8, 14, "#C5D6AE")}${diamonds(113, 86, 8, 14, "#C5D6AE")}
        <path d="M58 102h22v28H58z" fill="none" stroke="#3E7455" stroke-width="2"/>
        <path d="M10 170L32 184M190 170L168 184" stroke="#3E7455" stroke-width="2" stroke-linecap="round"/>
        <path d="M64 152Q70 202 66 252M136 152Q130 202 134 252" stroke="#000" opacity=".08" stroke-width="3" fill="none"/>
      </g>`,
        cake: () => `
      <g transform="translate(0 8)">
        <ellipse cx="100" cy="222" rx="94" ry="17" fill="#EDE7DA" stroke="#CFC6B3" stroke-width="2"/>
        <ellipse cx="100" cy="220" rx="70" ry="10" fill="#D9D1C0"/>
        <path d="M34 150V204Q100 222 166 204V150Z" fill="#6A432E"/>
        <path d="M34 112V156Q100 172 166 156V112Z" fill="#F5E9CC"/>
        <path d="M34 112V124Q100 140 166 124V112Z" fill="#E9D8AE" opacity=".6"/>
        <ellipse cx="100" cy="112" rx="66" ry="16" fill="#FBF3DD"/>
        <path d="M36 114Q42 140 50 120Q56 146 66 124Q74 118 80 126Q90 118 100 124Q112 118 120 126Q132 136 140 122Q150 150 158 122Q162 118 164 114Q140 134 100 134Q60 134 36 114Z" fill="#B3243D" opacity=".8"/>
        <circle cx="70" cy="102" r="11" fill="#C8344A"/><circle cx="130" cy="104" r="11" fill="#C8344A"/><circle cx="100" cy="94" r="11" fill="#D9485D"/>
        <circle cx="87" cy="106" r="9" fill="#A81F3B"/><circle cx="114" cy="108" r="9" fill="#A81F3B"/>
        <circle cx="56" cy="110" r="8" fill="#3B4C8F"/><circle cx="146" cy="108" r="8" fill="#3B4C8F"/><circle cx="100" cy="110" r="8" fill="#44579C"/>
        <g fill="#F5E5B8"><circle cx="66" cy="100" r="1.3"/><circle cx="74" cy="104" r="1.3"/><circle cx="126" cy="102" r="1.3"/><circle cx="134" cy="106" r="1.3"/><circle cx="97" cy="92" r="1.3"/><circle cx="104" cy="96" r="1.3"/></g>
        <path d="M94 82c6-10 16-10 22 0c-8 4-14 4-22 0z" fill="#4F8A4A"/>
      </g>`,
        beauty: () => `
      <g>
        <path d="M150 218C140 170 146 120 168 78" fill="none" stroke="#5E8F55" stroke-width="3" stroke-linecap="round"/>
        <path d="M152 190c-22-4-30-22-26-40c20 4 30 20 26 40z" fill="#7FA866"/><path d="M158 150c22-6 30-26 24-44c-20 6-28 24-24 44z" fill="#8FB77A"/><path d="M164 112c-18-8-22-26-14-40c16 8 20 24 14 40z" fill="#6E9A5C"/>
        <rect x="-40" y="214" width="280" height="60" fill="#E7DBC5"/>
        <ellipse cx="96" cy="216" rx="80" ry="8" fill="#000" opacity=".08"/>
        <rect x="62" y="98" width="46" height="118" rx="12" fill="#F2C4A4"/><rect x="68" y="106" width="8" height="100" rx="4" fill="#fff" opacity=".35"/>
        <rect x="78" y="80" width="14" height="20" fill="#F7EFE2"/><rect x="70" y="64" width="30" height="10" rx="4" fill="#F7EFE2"/><rect x="96" y="66" width="22" height="6" rx="3" fill="#F7EFE2"/>
        <rect x="68" y="142" width="34" height="40" rx="4" fill="#FBF4E8"/><g fill="#C9A98A"><rect x="73" y="150" width="24" height="3"/><rect x="73" y="158" width="18" height="3"/><rect x="73" y="166" width="22" height="3"/></g>
        <rect x="118" y="154" width="40" height="62" rx="9" fill="#E8B58F"/><rect x="124" y="142" width="28" height="14" rx="3" fill="#F7EFE2"/><rect x="124" y="170" width="28" height="20" rx="3" fill="#FBF4E8"/>
        <rect x="14" y="188" width="46" height="28" rx="6" fill="#E6D2B6"/><rect x="12" y="178" width="50" height="12" rx="4" fill="#F7EFE2"/>
      </g>`,
        phones: () => `
      <g transform="translate(0 18)">
        <ellipse cx="100" cy="216" rx="80" ry="10" fill="#000" opacity=".12"/>
        <path d="M34 152C34 54 166 54 166 152" fill="none" stroke="#262A33" stroke-width="14" stroke-linecap="round"/>
        <path d="M44 142C46 70 154 70 156 142" fill="none" stroke="#454B58" stroke-width="3" stroke-linecap="round" opacity=".7"/>
        <rect x="14" y="122" width="40" height="86" rx="20" fill="#2B2F38"/><rect x="40" y="130" width="20" height="70" rx="10" fill="#1B1D23"/>
        <rect x="146" y="122" width="40" height="86" rx="20" fill="#2B2F38"/><rect x="140" y="130" width="20" height="70" rx="10" fill="#1B1D23"/>
        <path d="M24 142v38M176 142v38" stroke="#4A5060" stroke-width="3" stroke-linecap="round"/>
      </g>`,
      };
      const LEAF_COLOR = { panjabi: "#7E9763", cake: "#8CA36A", beauty: "#7FA866", phones: "#8FA0A8" };
      const adLeavesSvg = (art) => branch(280, 78, -8, 1.1, LEAF_COLOR[art]) + branch(18, 312, -2, 1, LEAF_COLOR[art]);
      const adArtSvg = (art) =>
        `<svg viewBox="0 0 200 260" preserveAspectRatio="xMaxYMax meet" style="width:100%;height:100%;display:block">${PRODUCT[art]()}</svg>`;
      const CARD_BG = {
        panjabi: ["#EBDBC2", "#C9AC88"],
        cake: ["#80563A", "#38231A"],
        beauty: ["#F2EADB", "#D6C7AE"],
        phones: ["#DEDFEC", "#B7BAD0"],
      };
      const cardArtSvg = (art) => {
        const [a, b] = CARD_BG[art];
        let extra = "";
        if (art === "cake")
          extra =
            '<g fill="#F2B15B" opacity=".25"><circle cx="40" cy="40" r="22"/><circle cx="262" cy="52" r="30"/><circle cx="236" cy="150" r="18"/></g>';
        if (art === "panjabi")
          extra =
            '<rect x="214" y="0" width="86" height="188" fill="#fff" opacity=".14"/><rect x="0" y="150" width="300" height="38" fill="#B89A74" opacity=".35"/>';
        if (art === "beauty")
          extra =
            '<g transform="translate(230 188) rotate(-80) scale(1.1)"><path d="M0 0C28-34 88-38 120 0C88 38 28 34 0 0Z" fill="#7FA866" opacity=".55"/></g>';
        if (art === "phones") extra = '<circle cx="230" cy="40" r="60" fill="#fff" opacity=".25"/>';
        return `<svg viewBox="0 0 300 188" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs><linearGradient id="cg-${art}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs><rect width="300" height="188" fill="url(#cg-${art})"/>${extra}<g transform="translate(80 4) scale(.7)">${PRODUCT[art]()}</g></svg>`;
      };

      const EXAMPLES = {
        fashion: { art: "panjabi", name: "Classic Panjabi", price: 1299, feature: "Premium Cotton" },
        food: { art: "cake", name: "Berry Cheesecake", price: 1450, feature: "Fresh Berries" },
        beauty: { art: "beauty", name: "Rose Body Lotion", price: 890, feature: "Gentle Daily Care" },
        tech: { art: "phones", name: "Studio Headphones", price: 4990, feature: "Noise Cancelling" },
      };

      /* ---------------- Checks ---------------- */
      const CLAIMS = [
        /100\s?%/i,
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
      const MISSPELL = {
        premuim: "premium",
        premiun: "premium",
        cotten: "cotton",
        cottan: "cotton",
        quailty: "quality",
        qualty: "quality",
        gaurantee: "guarantee",
        guarentee: "guarantee",
        definately: "definitely",
        recieve: "receive",
        delievery: "delivery",
        delivary: "delivery",
        discout: "discount",
        comfertable: "comfortable",
        comfotable: "comfortable",
        origional: "original",
        orginal: "original",
        beutiful: "beautiful",
        beautifull: "beautiful",
        handmaid: "handmade",
        leater: "leather",
        lether: "leather",
        fabrik: "fabric",
        collecton: "collection",
        availble: "available",
        avaliable: "available",
        exclusve: "exclusive",
        limted: "limited",
        stylis: "stylish",
        hanmade: "handmade",
        organc: "organic",
        chesecake: "cheesecake",
      };
      const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
      const fmt = (n) => n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
      function parsePrice(s) {
        const c = String(s)
          .replace(/[০-৯]/g, (d) => BN_DIGITS.indexOf(d))
          .replace(/৳|tk\.?|[,\s]/gi, "");
        if (!/^(?:\d+(?:\.\d+)?|\.\d+)$/.test(c)) return Number.NaN;
        return Number(c);
      }

      /* ---------------- Elements & state ---------------- */
      const ad = $("#ad");
      const els = { name: $("#adName"), feature: $("#adFeature"), price: $("#adPrice") };
      const inputs = {
        name: $("#fName"),
        price: $("#fPrice"),
        feature: $("#fFeature"),
        adprice: $("#fAdPrice"),
        slider: $("#fSlider"),
      };
      const ui = {
        status: $("#status"),
        statusMsg: $("#statusMsg"),
        statusIcon: $("#statusIcon"),
        list: $("#checkList"),
        detailsBtn: $("#detailsBtn"),
        approve: $("#approveBtn"),
        approveLabel: $("#approveLabel"),
        approveHint: $("#approveHint"),
        copy: $("#copyBtn"),
        check: $("#checkBtn"),
        checkLabel: $("#checkLabel"),
      };
      const state = { art: "panjabi", checked: false, approved: false, busy: false, detailsOpen: false };
      let touring = false;
      let toastTimer;

      const isValid = () => inputs.name.value.trim().length > 0 && parsePrice(inputs.price.value) > 0;
      const renderArt = () => {
        $("#adArt").innerHTML = adArtSvg(state.art);
        $("#adLeaves").innerHTML = adLeavesSvg(state.art);
        ad.dataset.art = state.art;
      };

      function setSlider(n) {
        const max = Math.max(1500, Math.ceil((n * 1.15) / 100) * 100);
        inputs.slider.max = String(max);
        inputs.slider.value = String(Math.min(n, max));
        inputs.slider.style.setProperty("--p", ((Math.min(n, max) / max) * 100).toFixed(1) + "%");
      }
      function setAdPrice(n, from) {
        if (from !== "field") inputs.adprice.value = String(n);
        if (from !== "badge") els.price.textContent = "৳" + fmt(n);
        if (from !== "slider") setSlider(n);
        else
          inputs.slider.style.setProperty(
            "--p",
            ((Number(inputs.slider.value) / Number(inputs.slider.max)) * 100).toFixed(1) + "%",
          );
      }
      function syncAd() {
        els.name.textContent = inputs.name.value.trim();
        els.feature.textContent = inputs.feature.value.trim();
        const p = parsePrice(inputs.adprice.value);
        els.price.textContent = p > 0 ? "৳" + fmt(p) : "৳—";
        if (p > 0) setSlider(p);
      }
      function setText(key, value) {
        els[key].textContent = value;
        if (key === "name") inputs.name.value = value;
        if (key === "feature") inputs.feature.value = value;
      }
      const afterFix = () => {
        state.checked = false;
        state.approved = false;
        refresh();
      };
      function removeText(key, w) {
        setText(
          key,
          els[key].textContent
            .replace(w, "")
            .replace(/\s{2,}/g, " ")
            .replace(/\s([.,!?])/g, "$1")
            .trim(),
        );
        afterFix();
      }
      function replaceWord(key, w, s) {
        const fixed = /^[A-Z]/.test(w) ? s[0].toUpperCase() + s.slice(1) : s;
        setText(key, els[key].textContent.replace(new RegExp("\\b" + w + "\\b"), fixed));
        afterFix();
      }

      function runChecks() {
        const items = [];
        if (!inputs.name.value.trim()) items.push({ level: "err", msg: t("c.name.none") });
        const formP = parsePrice(inputs.price.value);
        const adP = parsePrice(els.price.textContent);
        const useForm = {
          label: t("c.price.fix", { form: fmt(formP || 0) }),
          run: () => {
            setAdPrice(formP);
            afterFix();
          },
        };
        if (!(formP > 0)) items.push({ level: "err", msg: t("c.price.none") });
        else if (!(adP > 0)) items.push({ level: "err", msg: t("c.price.adbad"), fix: useForm });
        else if (adP !== formP)
          items.push({ level: "err", msg: t("c.price.bad", { ad: fmt(adP), form: fmt(formP) }), fix: useForm });
        else items.push({ level: "ok", msg: t("c.price.ok") });

        const claimItems = [];
        for (const key of ["name", "feature"]) {
          for (const re of CLAIMS) {
            const m = re.exec(els[key].textContent);
            if (m) {
              const w = m[0];
              claimItems.push({
                level: "warn",
                msg: t("c.claims.bad", { w }),
                fix: { label: t("c.claims.fix"), run: () => removeText(key, w) },
              });
            }
          }
        }
        items.push(...(claimItems.length ? claimItems : [{ level: "ok", msg: t("c.claims.ok") }]));

        const spellItems = [];
        for (const key of ["name", "feature"]) {
          for (const m of els[key].textContent.matchAll(/[A-Za-z]+/g)) {
            const w = m[0];
            const sug = Object.prototype.hasOwnProperty.call(MISSPELL, w.toLowerCase())
              ? MISSPELL[w.toLowerCase()]
              : null;
            if (sug)
              spellItems.push({
                level: "err",
                msg: t("c.spell.bad", { w, s: sug }),
                fix: { label: t("c.spell.fix"), run: () => replaceWord(key, w, sug) },
              });
          }
        }
        items.push(...(spellItems.length ? spellItems : [{ level: "ok", msg: t("c.spell.ok") }]));
        return { items, issues: items.filter((i) => i.level !== "ok") };
      }

      function renderChecks(res) {
        ui.list.innerHTML = "";
        for (const it of res.items) {
          const li = document.createElement("li");
          li.className = "check";
          li.dataset.level = it.level;
          li.innerHTML = `<svg class="ck" aria-hidden="true"><use href="#${it.level === "ok" ? "i-checkc" : "i-flag"}"/></svg><span class="ck-msg"></span>`;
          li.querySelector(".ck-msg").textContent = it.msg;
          if (it.fix) {
            const b = document.createElement("button");
            b.type = "button";
            b.className = "fix";
            b.textContent = it.fix.label;
            b.addEventListener("click", it.fix.run);
            li.append(b);
          }
          ui.list.append(li);
        }
      }

      function refresh() {
        const res = runChecks();
        const valid = isValid();
        const issues = res.issues;
        renderChecks(res);

        const level = state.approved
          ? "ok"
          : issues.some((i) => i.level === "err")
            ? "err"
            : issues.length
              ? "warn"
              : "ok";
        ui.status.dataset.level = level;
        ui.statusIcon.setAttribute("href", level === "ok" ? "#i-check" : "#i-alert");
        ui.statusMsg.textContent = state.approved
          ? t("st.approved")
          : issues.length
            ? issues.length === 1
              ? t("st.issue1")
              : t("st.issueN", { n: issues.length })
            : t("c.price.ok");

        const showList = true;
        ui.list.hidden = !showList;
        ui.detailsBtn.hidden = true;
        ui.detailsBtn.textContent = state.detailsOpen ? t("hide") : t("details");
        ui.detailsBtn.setAttribute("aria-expanded", String(showList));

        const canApprove = state.checked && valid && issues.length === 0;
        ui.approve.disabled = state.approved || !canApprove;
        ui.approve.dataset.done = state.approved ? "1" : "";
        ui.approveLabel.textContent = state.approved ? t("approvedBtn") : t("approveBtn");
        ui.approveHint.textContent = t("needCheck");
        ui.approveHint.hidden = state.checked || state.approved;
        ui.copy.hidden = !state.approved;

        const stage = !valid ? 0 : !(state.checked && issues.length === 0) ? 2 : state.approved ? 4 : 3;
        $$(".step").forEach((s, i) => {
          s.dataset.state = i < stage ? "done" : i === stage ? "current" : "idle";
        });
      }

      /* ---------------- Interactions ---------------- */
      function touch() {
        state.checked = false;
        state.approved = false;
        refresh();
      }

      inputs.name.addEventListener("input", () => {
        els.name.textContent = inputs.name.value;
        touch();
      });
      inputs.feature.addEventListener("input", () => {
        els.feature.textContent = inputs.feature.value;
        touch();
      });
      inputs.price.addEventListener("input", touch);
      inputs.adprice.addEventListener("input", () => {
        const p = parsePrice(inputs.adprice.value);
        if (p > 0) setAdPrice(p, "field");
        else els.price.textContent = "৳—";
        touch();
      });
      inputs.slider.addEventListener("input", () => {
        setAdPrice(Number(inputs.slider.value), "slider");
        touch();
      });

      for (const [key, el] of Object.entries(els)) {
        el.addEventListener("input", () => {
          if (key === "name") inputs.name.value = el.textContent;
          if (key === "feature") inputs.feature.value = el.textContent;
          if (key === "price") {
            const p = parsePrice(el.textContent);
            if (p > 0) setAdPrice(p, "badge");
          }
          touch();
        });
        el.addEventListener("keydown", (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            el.blur();
          }
        });
        el.addEventListener("paste", (e) => {
          e.preventDefault();
          const txt = ((e.clipboardData || window.clipboardData).getData("text") || "").replace(/\s+/g, " ");
          document.execCommand("insertText", false, txt);
        });
      }

      async function checkAd() {
        if (state.busy) return;
        if (!isValid()) {
          refresh();
          (inputs.name.value.trim() ? inputs.price : inputs.name).focus();
          return;
        }
        state.busy = true;
        ui.check.disabled = true;
        ui.check.setAttribute("aria-busy", "true");
        ui.checkLabel.textContent = t("f.checking");
        ui.status.classList.add("is-checking");
        await wait(reduced ? 0 : 600);
        state.checked = true;
        state.approved = false;
        state.detailsOpen = true;
        state.busy = false;
        ui.status.classList.remove("is-checking");
        ui.check.disabled = false;
        ui.check.removeAttribute("aria-busy");
        ui.checkLabel.textContent = t("f.check");
        refresh();
      }

      function loadExample(key, { check = false } = {}) {
        const ex = EXAMPLES[key];
        if (!ex) return;
        inputs.name.value = ex.name;
        inputs.price.value = String(ex.price);
        inputs.feature.value = ex.feature;
        inputs.adprice.value = String(ex.price);
        state.art = ex.art;
        state.checked = false;
        state.approved = false;
        state.detailsOpen = false;
        renderArt();
        syncAd();
        refresh();
        if (check) void checkAd();
      }

      $("#adForm").addEventListener("submit", (e) => {
        e.preventDefault();
        void checkAd();
      });
      ui.approve.addEventListener("click", () => {
        if (!ui.approve.disabled) {
          state.approved = true;
          refresh();
        }
      });
      ui.detailsBtn.addEventListener("click", () => {
        state.detailsOpen = !state.detailsOpen;
        refresh();
      });

      const adText = () =>
        [els.name.textContent.trim(), els.feature.textContent.trim(), els.price.textContent.trim()].join("\n");
      function legacyCopy(text) {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.cssText = "position:fixed;opacity:0;top:0;left:0";
        document.body.append(ta);
        ta.select();
        let ok = false;
        try {
          ok = document.execCommand("copy");
        } catch (e) {
          ok = false;
        }
        ta.remove();
        return ok;
      }
      ui.copy.addEventListener("click", async () => {
        const text = adText();
        try {
          await navigator.clipboard.writeText(text);
          toast(t("copied"));
        } catch (e) {
          toast(legacyCopy(text) ? t("copied") : t("copyFail"));
        }
      });

      function toast(msg) {
        const el = $("#toast");
        el.textContent = msg;
        el.classList.add("show");
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => el.classList.remove("show"), 3200);
      }
      const scrollToEl = (el, block = "start") => el.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block });
      const goStage = (focusEl) => {
        scrollToEl($("#stage"));
        if (focusEl) setTimeout(() => focusEl.focus({ preventScroll: true }), reduced ? 0 : 450);
      };

      $$(".step").forEach((btn) =>
        btn.addEventListener("click", () => {
          const n = Number(btn.dataset.step);
          scrollToEl($("#stage"));
          setTimeout(
            () => {
              if (n === 1) inputs.name.focus({ preventScroll: true });
              else if (n === 2) els.name.focus({ preventScroll: true });
              else if (n === 3) ui.check.focus({ preventScroll: true });
              else ui.approve.focus({ preventScroll: true });
            },
            reduced ? 0 : 450,
          );
        }),
      );

      async function tour() {
        if (touring) return;
        touring = true;
        scrollToEl($("#how"), "center");
        await wait(reduced ? 100 : 500);
        for (const s of $$(".step")) {
          s.classList.add("is-tour");
          await wait(850);
          s.classList.remove("is-tour");
        }
        touring = false;
      }
      $("#seeHow").addEventListener("click", tour);
      $("#trySample").addEventListener("click", () => {
        if (!window.AdBanaoAuth) {
          location.hash = "#signin";
          return;
        }
        AdBanaoAuth.me()
          .then(() => {
            location.href = "/next/create";
          })
          .catch(() => {
            location.hash = "#signin";
          });
      });
      $("#learnBtn").addEventListener("click", () => scrollToEl($("#faq")));

      /* Features: staircase cards with small live previews */
      (function () {
        const st = $(".fstack");
        if (!st) return;
        const cards = [...st.querySelectorAll(".fc")];
        const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
        let ptype = "mouse";
        const later = (c, fn, ms) => {
          (c._t = c._t || []).push(setTimeout(fn, ms));
        };
        const clear = (c) => {
          (c._t || []).forEach(clearTimeout);
          c._t = [];
        };
        const restart = (c, cls) => {
          c.classList.remove(cls);
          void c.offsetWidth;
          c.classList.add(cls);
        };

        /* per-card previews */
        const val = (c) => c.querySelector(".ed-v");
        const demo = {
          1: { play: (c) => restart(c, "play"), reset: (c) => c.classList.remove("play") },
          2: {
            play(c) {
              const v0 = t("fd2.v0"),
                v1 = t("fd2.v1");
              let p = 0;
              while (p < v0.length && p < v1.length && v0[p] === v1[p]) p++;
              const frames = [];
              for (let k = v0.length; k >= p; k--) frames.push(v0.slice(0, k));
              for (let k = p + 1; k <= v1.length; k++) frames.push(v1.slice(0, k));
              c.dataset.s = "0";
              if (reduced) {
                val(c).textContent = v1;
                c.dataset.s = "2";
                return;
              }
              c.dataset.typing = "1";
              frames.forEach((f, i) =>
                later(
                  c,
                  () => {
                    val(c).textContent = f;
                  },
                  260 + i * 80,
                ),
              );
              const end = 260 + frames.length * 80;
              later(
                c,
                () => {
                  delete c.dataset.typing;
                  c.dataset.s = "1";
                },
                end + 80,
              );
              later(
                c,
                () => {
                  c.dataset.s = "2";
                },
                end + 900,
              );
            },
            reset(c) {
              delete c.dataset.typing;
              c.dataset.s = "0";
              val(c).textContent = t("fd2.v0");
            },
          },
          3: {
            play(c) {
              c.classList.remove("run", "done");
              if (reduced) {
                c.classList.add("run", "done");
                return;
              }
              later(c, () => c.classList.add("run"), 60);
              later(c, () => c.classList.add("done"), 1250);
            },
            reset(c) {
              c.classList.remove("run", "done");
            },
          },
          4: {
            play(c) {
              if (c.dataset.manual) return;
              later(c, () => setLg(c, "bn"), reduced ? 0 : 350);
            },
            reset(c) {
              delete c.dataset.manual;
              setLg(c, "en");
            },
          },
        };
        const setLg = (c, l) => {
          c.dataset.lg = l;
          c.querySelectorAll(".fsw").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.d === l)));
        };

        const run = (c) => {
          clear(c);
          demo[c.dataset.k].reset(c);
          demo[c.dataset.k].play(c);
        };
        const activate = (c) => {
          if (c.classList.contains("act")) return;
          c.classList.add("act");
          run(c);
        };
        const deactivate = (c) => {
          if (!c.classList.contains("act") && !c._t?.length) return;
          c.classList.remove("act");
          clear(c);
          demo[c.dataset.k].reset(c);
        };

        cards.forEach((c, i) => {
          c.style.setProperty("--i", i);
          c.addEventListener("pointerdown", (e) => {
            ptype = e.pointerType || "mouse";
          });
          c.addEventListener("pointerenter", (e) => {
            if (e.pointerType === "mouse") activate(c);
          });
          c.addEventListener("pointerleave", (e) => {
            if (e.pointerType === "mouse") deactivate(c);
          });
          c.addEventListener("focus", () => {
            if (c.matches(":focus-visible")) activate(c);
          });
          c.addEventListener("blur", () => deactivate(c));
          c.addEventListener("click", () => {
            if (ptype === "mouse") return;
            const was = c.classList.contains("act");
            cards.forEach(deactivate);
            if (!was) activate(c);
          });
          /* badge: replay the preview (or flip the language) */
          const tag = c.querySelector(".ftag");
          if (tag)
            tag.addEventListener("click", (e) => {
              e.stopPropagation();
              c.classList.add("act");
              run(c);
            });
        });

        /* export format chips */
        st.querySelectorAll(".chip").forEach((b) =>
          b.addEventListener("click", (e) => {
            e.stopPropagation();
            b.parentNode.querySelectorAll(".chip").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
            const c = b.closest(".fc");
            c.classList.add("act");
            run(c);
          }),
        );
        /* demo language switch */
        st.querySelectorAll(".fsw").forEach((b) =>
          b.addEventListener("click", (e) => {
            e.stopPropagation();
            const c = b.closest(".fc");
            clear(c);
            c.dataset.manual = "1";
            setLg(c, b.dataset.d);
          }),
        );

        document.addEventListener("click", (e) => {
          if (ptype !== "mouse" && !e.target.closest(".fc")) cards.forEach(deactivate);
        });
        /* keep previews in step with the site language */
        new MutationObserver(() =>
          cards.forEach((c) => {
            const on = c.classList.contains("act");
            clear(c);
            demo[c.dataset.k].reset(c);
            if (on) demo[c.dataset.k].play(c);
          }),
        ).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
        demo[2].reset(cards[1]);

        if (!("IntersectionObserver" in window) || reduced) return;
        st.classList.add("pre");
        const io = new IntersectionObserver(
          (es) => {
            if (es.some((e) => e.isIntersecting)) {
              st.classList.remove("pre");
              st.classList.add("in");
              io.disconnect();
            }
          },
          { threshold: 0.25 },
        );
        io.observe(st);
      })();

      /* One horizontal 360° flip of the ad card on the first scroll */
      (function () {
        let flipped = false,
          io = null;
        const flip = () => {
          if (flipped) return;
          const r = $(".win").getBoundingClientRect();
          if (r.bottom < 0 || r.top > innerHeight) return;
          flipped = true;
          ["scroll", "wheel", "touchmove", "keydown"].forEach((ev) => window.removeEventListener(ev, flip, true));
          if (io) io.disconnect();
          if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
          const win = $(".win");
          const wide = matchMedia("(min-width: 960px)").matches;
          const y0 = wide ? -9 : 0;
          const tf = (y) => `perspective(1600px) rotateY(${y}deg)` + (wide ? " rotateX(3deg) rotateZ(1.2deg)" : "");
          win.animate([{ transform: tf(y0) }, { transform: tf(y0 + 360) }], { duration: 1400, easing: "ease-in-out" });
        };
        ["scroll", "wheel", "touchmove", "keydown"].forEach((ev) =>
          window.addEventListener(ev, flip, { passive: true, capture: true }),
        );
        if ("IntersectionObserver" in window) {
          let first = true;
          io = new IntersectionObserver(
            () => {
              if (first) {
                first = false;
                return;
              }
              flip();
            },
            { threshold: [0.2, 0.5, 0.8] },
          );
          io.observe($(".win"));
        }
        setTimeout(flip, 500);
      })();

      /* Header */
      const menuBtn = $("#menuBtn");
      const mobileNav = $("#mobileNav");
      function setMenu(open) {
        mobileNav.hidden = !open;
        menuBtn.setAttribute("aria-expanded", String(open));
        menuBtn.querySelector("use").setAttribute("href", open ? "#i-close" : "#i-menu");
      }
      menuBtn.addEventListener("click", () => setMenu(mobileNav.hidden));
      mobileNav.addEventListener("click", (e) => {
        if (e.target.closest("a")) setMenu(false);
      });
      document.addEventListener("click", (e) => {
        const b = e.target.closest("[data-act]");
        if (!b) return;
        setMenu(false);
        if (b.dataset.act === "start") location.hash = "#signup";
        else if (b.dataset.act === "signin") location.hash = "#signin";
      });

      function applyLang() {
        document.documentElement.lang = lang;
        $$("[data-i18n]").forEach((e) => {
          e.textContent = t(e.dataset.i18n);
        });
        $$("[data-i18n-html]").forEach((e) => {
          e.innerHTML = t(e.dataset.i18nHtml);
        });
        $$("[data-i18n-aria]").forEach((e) => e.setAttribute("aria-label", t(e.dataset.i18nAria)));
        $$("[data-l]").forEach((s) => s.classList.toggle("on", s.dataset.l === lang));
        $$(".ex .lab").forEach((e) => {
          e.textContent = t(e.dataset.k);
        });
        if (state.busy) ui.checkLabel.textContent = t("f.checking");
        refresh();
      }
      $("#langBtn").addEventListener("click", () => {
        lang = lang === "en" ? "bn" : "en";
        store.set("adbanao-lang", lang);
        applyLang();
      });

      const root = document.documentElement;
      const themeBtn = $("#themeBtn");
      const effectiveTheme = () => root.dataset.theme || "light";
      const syncThemeBtn = () => {
        themeBtn.dataset.mode = effectiveTheme();
      };
      const savedTheme = store.get("adbanao-theme");
      root.dataset.theme = savedTheme === "dark" ? "dark" : "light";
      themeBtn.addEventListener("click", () => {
        const next = effectiveTheme() === "dark" ? "light" : "dark";
        root.dataset.theme = next;
        store.set("adbanao-theme", next);
        syncThemeBtn();
      });
      matchMedia("(prefers-color-scheme: dark)").addEventListener("change", syncThemeBtn);

      /* Example cards */
      const PHOTOS = {
        panjabi: "/assets/img/9646be80d5.jpg",
        cake: "/assets/img/472341ffd5.jpg",
        beauty: "/assets/img/485f188e20.jpg",
        phones: "/assets/img/60debb24c6.jpg",
      };

      const ORDER = Object.keys(EXAMPLES);
      const OPOS = { panjabi: "48% 50%", cake: "56% 50%", beauty: "50% 50%", phones: "52% 50%" };
      const shot = (k) => PHOTOS[EXAMPLES[k].art];
      const bnDig = (v) => String(v).replace(/\d/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);
      const loc = (v) => (lang === "bn" ? bnDig(v) : String(v));
      const pad2 = (n) => loc(String(n).padStart(2, "0"));
      const esc = (x) => String(x).replace(/&/g, "&amp;").replace(/</g, "&lt;");

      /* Editorial showcase: one featured visual, three supporting ones */
      function buildExamples() {
        const root = $("#exShow");
        if (!root) return;
        const frame = $("#shFrame"),
          imgs = [...frame.querySelectorAll("img")],
          chip = $(".sh-cur", frame);
        const title = $("#shTitle"),
          desc = $("#shDesc"),
          plate = $("#shPlate");
        const idx = $("#shIdx"),
          others = $("#shOthers");
        let sel = 0;

        ORDER.forEach((k, i) => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "sh-n";
          b.dataset.i = i;
          idx.append(b);
        });
        for (let s = 0; s < 3; s++) {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "sh-th";
          b.style.setProperty("--k", s);
          b.innerHTML = '<span class="sh-ph"><img alt=""></span><span class="sh-cap"><i></i><b></b></span>';
          others.append(b);
        }
        const thumbs = [...others.children],
          dots = [...idx.children];

        function swapImage() {
          const key = ORDER[sel];
          const front = imgs.find((m) => m.classList.contains("cur")),
            back = imgs.find((m) => m !== front);
          back.src = shot(key);
          back.style.setProperty("--op", OPOS[EXAMPLES[key].art]);
          back.classList.remove("enter");
          void back.offsetWidth;
          front.classList.remove("cur");
          back.classList.add("cur");
          if (!reduced) back.classList.add("enter");
        }

        function paint(animate) {
          const key = ORDER[sel],
            ex = EXAMPLES[key],
            label = t("ex." + key);
          title.innerHTML =
            '<span class="in' +
            (animate ? "" : " st") +
            '">' +
            esc(label).replace(/\s(&amp;|ও)\s/, " <em>$1</em> ") +
            "</span>";
          desc.textContent = t("ex.d." + key);
          if (animate) {
            desc.style.animation = "none";
            void desc.offsetWidth;
            desc.style.animation = "";
          }
          plate.classList.toggle("st", !animate);
          plate.innerHTML =
            '<span class="sh-pn">' +
            pad2(sel + 1) +
            '</span><span class="sh-pt"><small>' +
            esc(t("ex.sample")) +
            "</small><b>" +
            esc(ex.name) +
            "</b><span>" +
            esc(ex.feature) +
            " · ৳" +
            loc(fmt(ex.price)) +
            "</span></span>";
          $("#shNum").textContent = pad2(sel + 1);
          $("#shTot").textContent = pad2(ORDER.length);
          $("#shBar").style.transform = "scaleX(" + (sel + 1) / ORDER.length + ")";
          frame.setAttribute("aria-label", t("ex.try") + ": " + label);
          dots.forEach((d, i) => {
            d.textContent = pad2(i + 1);
            d.setAttribute("aria-pressed", String(i === sel));
            d.setAttribute("aria-label", t("ex." + ORDER[i]));
          });
          const rest = ORDER.map((_, i) => i).filter((i) => i !== sel);
          thumbs.forEach((b, s) => {
            const i = rest[s],
              k = ORDER[i],
              im = $("img", b);
            b.dataset.i = i;
            im.src = shot(k);
            im.style.setProperty("--op", OPOS[EXAMPLES[k].art]);
            $(".sh-ph", b).style.setProperty("--op", OPOS[EXAMPLES[k].art]);
            $("i", b).textContent = pad2(i + 1);
            $("b", b).textContent = t("ex." + k);
            b.setAttribute("aria-label", t("ex." + k));
            if (animate && !reduced) {
              b.classList.remove("sw");
              void b.offsetWidth;
              b.classList.add("sw");
            }
          });
          if (animate) swapImage();
        }

        const select = (i) => {
          if (i === sel) return;
          sel = i;
          paint(true);
        };
        const go = () => {
          loadExample(ORDER[sel], { check: true });
          scrollToEl($("#stage"));
        };
        frame.addEventListener("click", go);
        $("#shTry").addEventListener("click", go);
        thumbs.forEach((b) => b.addEventListener("click", () => select(+b.dataset.i)));
        dots.forEach((d, i) => d.addEventListener("click", () => select(i)));
        idx.addEventListener("keydown", (e) => {
          const d =
            e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
          if (!d) return;
          e.preventDefault();
          const n = (sel + d + ORDER.length) % ORDER.length;
          select(n);
          dots[n].focus();
        });

        /* pointer-following "Try it" chip (mouse only) */
        if (matchMedia("(hover: hover) and (pointer: fine)").matches) {
          const mv = (e) => {
            const r = frame.getBoundingClientRect();
            chip.style.transform =
              "translate3d(" + (e.clientX - r.left) + "px," + (e.clientY - r.top) + "px,0) translate(-50%,-50%)";
          };
          frame.addEventListener("pointerenter", mv);
          frame.addEventListener("pointermove", mv);
        }

        imgs[0].src = shot(ORDER[0]);
        imgs[0].style.setProperty("--op", OPOS[EXAMPLES[ORDER[0]].art]);
        paint(false);
        new MutationObserver(() => paint(false)).observe(document.documentElement, {
          attributes: true,
          attributeFilter: ["lang"],
        });

        if ("IntersectionObserver" in window && !reduced) {
          root.classList.add("pre");
          [...root.querySelectorAll(".sh-info > *")].forEach((el, i) => el.style.setProperty("--i", i));
          const io = new IntersectionObserver(
            (es) => {
              if (es.some((e) => e.isIntersecting)) {
                root.classList.remove("pre");
                root.classList.add("in");
                io.disconnect();
              }
            },
            { threshold: 0.15 },
          );
          io.observe(root);
        }
      }

      /* Closing band: shield draws in, gentle pointer parallax */
      function initAssure() {
        const band = $(".assure");
        if (!band) return;
        const art = $(".assure-art", band),
          btn = $("#learnBtn");
        if (!reduced && matchMedia("(hover: hover) and (pointer: fine)").matches) {
          band.addEventListener("pointermove", (e) => {
            const r = band.getBoundingClientRect();
            band.style.setProperty("--px", (((e.clientX - r.left) / r.width - 0.5) * 2).toFixed(3));
            band.style.setProperty("--py", (((e.clientY - r.top) / r.height - 0.5) * 2).toFixed(3));
          });
          band.addEventListener("pointerleave", () => {
            band.style.setProperty("--px", 0);
            band.style.setProperty("--py", 0);
          });
        }
        const redraw = () => {
          if (reduced) return;
          art.classList.remove("redraw");
          void art.getBoundingClientRect();
          art.classList.add("redraw");
        };
        btn.addEventListener("pointerenter", redraw);
        btn.addEventListener("focus", redraw);
        if ("IntersectionObserver" in window && !reduced) {
          band.classList.add("pre");
          const io = new IntersectionObserver(
            (es) => {
              if (es.some((e) => e.isIntersecting)) {
                band.classList.remove("pre");
                band.classList.add("in");
                io.disconnect();
              }
            },
            { threshold: 0.25 },
          );
          io.observe(band);
        }
      }

      /* Boot */
      renderArt();
      syncAd();
      buildExamples();
      initAssure();
      syncThemeBtn();
      applyLang();
    })();
  }
  {
    (function () {
      var ov = document.getElementById("authView"),
        fr = document.getElementById("authFrame"),
        hdr = document.querySelector("header"),
        loaded = false,
        pending = null;
      function theme() {
        return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      }
      function lang() {
        return document.documentElement.lang === "bn" ? "bn" : "en";
      }
      function sizeFrame() {
        ov.style.setProperty("--hdrH", (hdr ? hdr.offsetHeight : 70) + "px");
      }
      function send(mode) {
        var d = { type: "ab-open", mode: mode, theme: theme(), lang: lang() };
        if (loaded && fr.contentWindow) fr.contentWindow.postMessage(d, location.origin);
        else pending = d;
      }
      function load() {
        if (fr.getAttribute("data-ready")) return;
        fr.setAttribute("data-ready", "1");
        fr.addEventListener("load", function () {
          loaded = true;
          if (pending && fr.contentWindow) {
            fr.contentWindow.postMessage(pending, location.origin);
            pending = null;
          }
        });
        fr.srcdoc = document.getElementById("authSrc").textContent.replace(/<\\\/script/g, "</script");
      }
      function page(on) {
        ["main", "footer"].forEach(function (t) {
          var e = document.querySelector(t);
          if (e) e.style.display = on ? "none" : "";
        });
      }
      function show(mode) {
        load();
        sizeFrame();
        ov.hidden = false;
        page(true);
        window.scrollTo(0, 0);
        send(mode);
      }
      function hide() {
        if (ov.hidden) return false;
        ov.hidden = true;
        page(false);
        return true;
      }
      function route() {
        var h = location.hash;
        if (h === "#signin") show("in");
        else if (h === "#signup") show("up");
        else if (hide() && h.length > 1) {
          var el = document.getElementById(h.slice(1));
          if (el)
            setTimeout(function () {
              el.scrollIntoView();
            }, 0);
        }
      }
      function goHome(then) {
        if (location.hash === "#signin" || location.hash === "#signup") {
          location.hash = "#top";
        }
        hide();
        if (then === "start") {
          var b = document.getElementById("trySample");
          if (b)
            setTimeout(function () {
              b.click();
            }, 60);
        }
      }
      addEventListener("hashchange", route);
      addEventListener("resize", function () {
        if (!ov.hidden) sizeFrame();
      });
      addEventListener("keydown", function (e) {
        if (e.key === "Escape" && !ov.hidden) goHome("home");
      });
      new MutationObserver(function () {
        if (!ov.hidden && loaded && fr.contentWindow)
          fr.contentWindow.postMessage({ type: "ab-sync", theme: theme(), lang: lang() }, location.origin);
      }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "lang"] });
      addEventListener("message", function (e) {
        if (e.source !== fr.contentWindow) return;
        var d = e.data || {};
        if (d.type === "ab-go") goHome(d.to);
        else if (d.type === "ab-mode") {
          try {
            history.replaceState(null, "", d.mode === "up" ? "#signup" : "#signin");
          } catch (_) {}
        }
      });
      route();
    })();
  }
  {
    /* Signed-in state for the home page header: circular avatar badge with a menu. */
    (function () {
      var L = {
        en: { dash: "Dashboard", profile: "Profile", out: "Sign out", admin: "Admin", acct: "Account menu" },
        bn: { dash: "ড্যাশবোর্ড", profile: "প্রোফাইল", out: "সাইন আউট", admin: "অ্যাডমিন", acct: "অ্যাকাউন্ট মেনু" },
      };
      function lang() {
        return document.documentElement.lang === "bn" ? "bn" : "en";
      }
      function $(id) {
        return document.getElementById(id);
      }
      var user = null;
      function initial(u) {
        var n = (u.display_name || u.email || "?").trim();
        return (Array.from(n)[0] || "?").toUpperCase();
      }
      function mobile(on) {
        document.querySelectorAll("#mobileNav .no-sm").forEach(function (e) {
          e.hidden = on;
        });
        var old = $("mobAcct");
        if (old) old.remove();
        if (!on) return;
        var box = document.createElement("div");
        box.id = "mobAcct";
        box.innerHTML =
          '<a href="/next/dashboard" class="no-sm" data-d></a><a href="/next/profile" data-p></a><a href="/next/admin" data-a hidden></a><button type="button" data-o></button>';
        $("mobileNav").appendChild(box);
        box.style.display = "contents";
        box.querySelector("[data-o]").onclick = signout;
      }
      function paint() {
        if (!user) return;
        var t = L[lang()];
        $("avatarBtn").setAttribute("aria-label", t.acct + ": " + user.email);
        $("avDash").textContent = t.dash;
        $("avProfile").textContent = t.profile;
        $("avOut").textContent = t.out;
        $("avAdmin").textContent = t.admin;
        var m = $("mobAcct");
        if (m) {
          m.querySelector("[data-d]").textContent = t.dash;
          m.querySelector("[data-p]").textContent = t.profile + " (" + user.display_name + ")";
          m.querySelector("[data-o]").textContent = t.out;
          m.querySelector("[data-a]").textContent = t.admin;
        }
      }
      function setIn(u) {
        user = u;
        $("avatarBtn").textContent = initial(u);
        showNavAvatar($("avatarBtn"), u);
        $("avatarBtn").title = u.display_name + " (" + u.email + ")";
        $("avName").textContent = u.display_name;
        $("avEmail").textContent = u.email;
        var admin = u.role === "admin";
        $("avAdmin").hidden = !admin;
        $("avatarWrap").classList.add("on");
        $("dashBtn").classList.add("on");
        document.querySelectorAll("header .only-sm").forEach(function (e) {
          e.hidden = true;
          e.style.display = "none";
        });
        mobile(true);
        var m = $("mobAcct");
        if (m) m.querySelector("[data-a]").hidden = !admin;
        paint();
        // Leave the sign-in screen and show the home page with the badge visible.
        if (location.hash === "#signin" || location.hash === "#signup") {
          location.hash = "#top";
        }
      }
      function setOut() {
        user = null;
        $("avatarWrap").classList.remove("on");
        $("dashBtn").classList.remove("on");
        document.querySelectorAll("header .only-sm").forEach(function (e) {
          e.hidden = false;
          e.style.display = "";
        });
        mobile(false);
      }
      function signout() {
        AdBanaoAuth.logout()
          .catch(function () {})
          .then(function () {
            setOut();
            location.href = "/next/";
          });
      }
      function refresh() {
        if (window.AdBanaoAuth) return AdBanaoAuth.me().then(setIn, setOut);
      }
      $("avatarBtn").addEventListener("click", function (e) {
        e.stopPropagation();
        var m = $("avatarMenu");
        m.hidden = !m.hidden;
        this.setAttribute("aria-expanded", String(!m.hidden));
      });
      document.addEventListener("click", function (e) {
        if (!e.target.closest("#avatarWrap")) {
          $("avatarMenu").hidden = true;
          $("avatarBtn").setAttribute("aria-expanded", "false");
        }
      });
      document.addEventListener("keydown", function (e) {
        if (e.key === "Escape") $("avatarMenu").hidden = true;
      });
      $("avOut").addEventListener("click", signout);
      addEventListener("message", function (e) {
        var f = $("authFrame");
        if (f && e.source === f.contentWindow && e.data && e.data.type === "ab-authed") {
          refresh();
        }
      });
      new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
      refresh();
    })();
  }
}
