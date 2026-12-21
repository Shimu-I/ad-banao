import { LegalPage, type LegalText } from "@/components/LegalPage";

const enItems: Array<[string, string]> = [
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

const bnItems: Array<[string, string]> = [
  [
    "AdBanao কী",
    "AdBanao একটি বিনামূল্যের শিক্ষার্থী প্রকল্প। এটি ছোট ব্যবসাকে পণ্যের বিজ্ঞাপন বানাতে সাহায্য করে এবং শেয়ার করার আগে ভুল দাম, ঝুঁকিপূর্ণ দাবি ও বানান ভুল ধরিয়ে দেয়। এটি যেমন আছে তেমনই দেওয়া হয়; সাইট সবসময় চালু থাকবে, সব সুবিধা থাকবে বা আপনার তথ্য কতদিন রাখা হবে, সে বিষয়ে কোনো প্রতিশ্রুতি নেই।",
  ],
  [
    "আপনার অ্যাকাউন্ট",
    "নিজের ইমেইল ঠিকানা ব্যবহার করুন এবং পাসওয়ার্ড গোপন রাখুন। আপনার অ্যাকাউন্ট দিয়ে যা করা হয় তার দায়িত্ব আপনার। অন্য কেউ আপনার অ্যাকাউন্ট ব্যবহার করেছে মনে হলে সাইট যিনি চালান তাঁকে জানান।",
  ],
  [
    "আপনি যা দেন",
    "শুধু সেই ছবি, লোগো, নাম ও লেখা দিন যা ব্যবহারের অধিকার আপনার আছে। বেআইনি, আপত্তিকর, বিভ্রান্তিকর বা গোপনীয় কিছু দেবেন না, এবং অন্যের ব্যক্তিগত তথ্য লিখবেন না।",
  ],
  [
    "আপনার বিজ্ঞাপন",
    "আপনি যে বিজ্ঞাপন বানান তা আপনারই। যাচাই ও প্রস্তাবিত লেখা শুধু সাহায্য। যন্ত্রের লেখা ভুল হতে পারে, যাচাইও সব ধরতে নাও পারে। তাই প্রতিটি বিজ্ঞাপন নিজে পড়ে নিন; যা প্রকাশ করবেন তার দায়িত্ব আপনার।",
  ],
  [
    "সাইট ন্যায্যভাবে ব্যবহার",
    "সাইট ভাঙার চেষ্টা, অন্যের অ্যাকাউন্টে ঢোকা, স্বয়ংক্রিয়ভাবে অসংখ্য অনুরোধ পাঠানো বা কারও ক্ষতি করতে এটি ব্যবহার করবেন না। যারা এসব করে, তাদের লেখা সরানো বা অ্যাকাউন্ট বন্ধ করা হতে পারে।",
  ],
  [
    "যে বিনামূল্যের সেবার ওপর নির্ভর করি",
    "AdBanao বিনামূল্যের হোস্টিং, বিনামূল্যের ডেটাবেস, একটি মেইল সেবা ও বিনামূল্যের এআই সেবায় চলে। এর কোনোটি বদলালে বা বন্ধ হলে AdBanao-র কিছু অংশও বদলাতে বা বন্ধ হতে পারে।",
  ],
  [
    "কোনো নিশ্চয়তা নেই",
    "আইন যতটা অনুমতি দেয়, হারানো তথ্য, বিক্রি কমে যাওয়া বা সাইট ব্যবহারের ফলে অন্য কোনো ক্ষতির জন্য AdBanao বা এর নির্মাতারা দায়ী নন। এই পাতা একটি শিক্ষার্থী প্রকল্পের জন্য সহজ ভাষায় লেখা, এটি আইনি পরামর্শ নয়।",
  ],
  [
    "গোপনীয়তা ও পরিবর্তন",
    "আপনার সম্পর্কে আমরা কী রাখি তা গোপনীয়তা নীতিতে বলা আছে। আমরা এই শর্ত বদলাতে পারি; সবচেয়ে নতুন সংস্করণ সবসময় এই পাতায় থাকে।",
  ],
];

const text: Record<"en" | "bn", LegalText> = {
  en: {
    title: "Terms of use",
    lead: "The simple rules for using AdBanao, in plain words.",
    items: enItems,
    other: { href: "/next/privacy", label: "Read the Privacy notice" },
    footer: "AdBanao is a student project at United International University.",
    back: "Back to AdBanao",
  },
  bn: {
    title: "ব্যবহারের শর্ত",
    lead: "AdBanao ব্যবহারের সহজ নিয়ম, সহজ ভাষায়।",
    items: bnItems,
    other: { href: "/next/privacy", label: "গোপনীয়তা নীতি পড়ুন" },
    footer: "AdBanao ইউনাইটেড ইন্টারন্যাশনাল ইউনিভার্সিটির একটি শিক্ষার্থী প্রকল্প।",
    back: "AdBanao-তে ফিরুন",
  },
};

export function Terms() {
  return <LegalPage text={text} />;
}
