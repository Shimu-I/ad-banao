import { LegalPage, type LegalText, parseNotice } from "../components/LegalPage";

const enItems = parseNotice(`
What we keep
Your email address and a scrambled form of your password (we cannot read your password). If you add them: your name, business name, phone number and language. Your brands, products, product photos, the ads you make, and a short log of what you did on the site (such as signing in or creating an ad).

Why
To let you sign in, to make and save your ads, and to keep the site safe. We do not sell your data and we do not send marketing email.

Email
When you sign up we email you a 6-digit code to confirm the address is yours, and if you ask to reset your password we email you a link. They are sent through Gmail (a Google service). Those are the only emails we send.

AI services
To write ad text we may send the product details you typed (name, price, features) and what you write when you describe an ad in your own words (without phone numbers, emails and links) to a free AI service (Google Gemini, Groq, OpenRouter or Cloudflare), which may use what it receives. When you upload a photo, we may send a small copy of it to Cloudflare or Google Gemini to check that it is suitable for an ad. When you ask an AI what it thinks of an ad, we send one of these two a small copy of the finished picture, with what is written on it, and the brief of the ad. Removing a photo background happens in your own browser. Please do not enter confidential material.

Where it is stored
On free hosting: the site runs on Render and the database is on Supabase (in Singapore). Your browser keeps one sign-in cookie so you stay signed in.

Your choices
You can edit your profile and your ads any time. You can download a backup of your brands, products and ads, and delete your account yourself, from your Profile page. Deleting removes your account and everything you made.

Who runs this
AdBanao is a student project. It is free and is provided as it is, without promises about uptime or about how long data is kept.
`);

const bnItems = parseNotice(`
আমরা যা রাখি
আপনার ইমেইল ঠিকানা এবং পাসওয়ার্ডের একটি এলোমেলো রূপ (আমরা আপনার পাসওয়ার্ড পড়তে পারি না)। আপনি দিলে: নাম, ব্যবসার নাম, ফোন নম্বর ও ভাষা। এছাড়া আপনার ব্র্যান্ড, পণ্য, পণ্যের ছবি, বানানো বিজ্ঞাপন, এবং সাইটে আপনি কী করেছেন তার একটি ছোট তালিকা (যেমন সাইন-ইন বা বিজ্ঞাপন বানানো)।

কেন
যাতে আপনি সাইন-ইন করতে পারেন, বিজ্ঞাপন বানিয়ে সংরক্ষণ করতে পারেন এবং সাইট নিরাপদ থাকে। আমরা আপনার তথ্য বিক্রি করি না এবং বিজ্ঞাপনী ইমেইল পাঠাই না।

ইমেইল
সাইন-আপের সময় ঠিকানাটি আপনার কি না নিশ্চিত করতে আমরা ৬ সংখ্যার একটি কোড পাঠাই, আর পাসওয়ার্ড বদলাতে চাইলে একটি লিংক পাঠাই। এগুলো Gmail (গুগলের সেবা) দিয়ে যায়। আমরা শুধু এই ইমেইলগুলোই পাঠাই।

এআই সেবা
বিজ্ঞাপনের লেখা বানাতে আপনার দেওয়া পণ্যের তথ্য (নাম, দাম, বৈশিষ্ট্য) এবং নিজের ভাষায় লেখা বিজ্ঞাপনের বর্ণনা (ফোন নম্বর, ইমেইল ও লিংক বাদ দিয়ে) একটি বিনামূল্যের এআই সেবায় (Google Gemini, Groq, OpenRouter বা Cloudflare) পাঠানো হতে পারে, যারা পাওয়া তথ্য ব্যবহার করতে পারে। আপনি ছবি আপলোড করলে সেটি বিজ্ঞাপনের উপযুক্ত কি না দেখতে আমরা তার একটি ছোট কপি Cloudflare বা Google Gemini-তে পাঠাতে পারি। কোনো বিজ্ঞাপন নিয়ে এআইয়ের মতামত চাইলে তৈরি ছবির একটি ছোট কপি (ছবির সব লেখাসহ) এবং বিজ্ঞাপনের ব্রিফ এই দুটির একটিতে পাঠানো হয়। ছবির ব্যাকগ্রাউন্ড সরানো আপনার নিজের ব্রাউজারেই হয়। অনুগ্রহ করে গোপনীয় কিছু লিখবেন না।

কোথায় থাকে
বিনামূল্যের হোস্টিংয়ে: সাইট চলে Render-এ এবং ডেটাবেস Supabase-এ (সিঙ্গাপুরে)। আপনি সাইন-ইন থাকতে আপনার ব্রাউজার একটি সাইন-ইন কুকি রাখে।

আপনার পছন্দ
আপনি যেকোনো সময় প্রোফাইল ও বিজ্ঞাপন বদলাতে পারেন। নিজের প্রোফাইল পাতা থেকে ব্র্যান্ড, পণ্য ও বিজ্ঞাপনের ব্যাকআপ নামাতে এবং নিজের অ্যাকাউন্ট মুছতে পারেন। মুছলে আপনার অ্যাকাউন্ট ও আপনার বানানো সবকিছু সরে যায়।

কারা চালায়
AdBanao একটি শিক্ষার্থী প্রকল্প। এটি বিনামূল্যের এবং যেমন আছে তেমনই দেওয়া হয়; সাইট কতক্ষণ চালু থাকবে বা তথ্য কতদিন থাকবে সে বিষয়ে কোনো প্রতিশ্রুতি নেই।
`);

const text: Record<"en" | "bn", LegalText> = {
  en: {
    title: "Privacy notice",
    lead: "What AdBanao keeps about you, in plain words.",
    items: enItems,
    otherLabel: "Read the Terms",
  },
  bn: {
    title: "গোপনীয়তা নীতি",
    lead: "AdBanao আপনার সম্পর্কে কী রাখে, সহজ ভাষায়।",
    items: bnItems,
    otherLabel: "ব্যবহারের শর্ত পড়ুন",
  },
};

/** The privacy notice at /privacy. */
export function Privacy() {
  return <LegalPage text={text} otherHref="/terms" />;
}
