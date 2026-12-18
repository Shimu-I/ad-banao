/* oxlint-disable */
// @ts-nocheck
/* The behaviour of the old admin-login.html page, copied unchanged. It is replaced piece by piece with React components. */
export function run(): void {
  (function () {
    var t = null,
      l = null;
    try {
      t = localStorage.getItem("adbanao-theme");
      l = localStorage.getItem("adbanao-lang");
    } catch (e) {}
    if (t !== "light" && t !== "dark") t = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", t);
    document.documentElement.setAttribute("lang", l === "bn" ? "bn" : "en");
  })();

  (function () {
    "use strict";
    var $ = function (s) {
      return document.querySelector(s);
    };
    var T = {
      en: {
        badge: "Admin area",
        title: "Admin sign in",
        sub: "Restricted area. Enter your admin email, password and secret word.",
        email: "Admin email",
        pw: "Password",
        secret: "Secret word",
        hint: "The secret word is a second password that only admins have.",
        go: "Verify and sign in",
        wait: "Checking…",
        normal: "Not an admin? Sign in as a normal user",
        back: "Back to the website",
        note: "Lost your secret word? Ask the person who runs the server. It cannot be reset from this page.",
        tag: "Secure access for AdBanao admins",
        emailPh: "admin@example.com",
        pwPh: "Enter your password",
        secretPh: "Your secret word",
        eEmail: "Enter a valid email address.",
        ePw: "Enter your password.",
        eSecret: "Enter your secret word.",
        show: "Show",
        hide: "Hide",
        bad: "Incorrect email, password or secret word.",
        suspended: "This account has been suspended. Contact support.",
        net: "Cannot reach the server. Check your connection and try again.",
        fail: "Something went wrong. Try again.",
      },
      bn: {
        badge: "অ্যাডমিন এলাকা",
        title: "অ্যাডমিন সাইন-ইন",
        sub: "সীমিত এলাকা। আপনার অ্যাডমিন ইমেইল, পাসওয়ার্ড ও সিক্রেট ওয়ার্ড দিন।",
        email: "অ্যাডমিন ইমেইল",
        pw: "পাসওয়ার্ড",
        secret: "সিক্রেট ওয়ার্ড",
        hint: "সিক্রেট ওয়ার্ড হলো দ্বিতীয় পাসওয়ার্ড, যা শুধু অ্যাডমিনদের কাছে থাকে।",
        go: "যাচাই করে সাইন-ইন",
        wait: "যাচাই হচ্ছে…",
        normal: "অ্যাডমিন নন? সাধারণ ব্যবহারকারী হিসেবে সাইন-ইন করুন",
        back: "ওয়েবসাইটে ফিরুন",
        note: "সিক্রেট ওয়ার্ড হারিয়ে ফেলেছেন? যিনি সার্ভার চালান তাঁকে বলুন। এই পেজ থেকে রিসেট করা যায় না।",
        tag: "অ্যাডবানাও অ্যাডমিনদের জন্য নিরাপদ প্রবেশ",
        emailPh: "admin@example.com",
        pwPh: "আপনার পাসওয়ার্ড দিন",
        secretPh: "আপনার সিক্রেট ওয়ার্ড",
        eEmail: "সঠিক ইমেইল ঠিকানা দিন।",
        ePw: "পাসওয়ার্ড দিন।",
        eSecret: "সিক্রেট ওয়ার্ড দিন।",
        show: "দেখান",
        hide: "লুকান",
        bad: "ইমেইল, পাসওয়ার্ড বা সিক্রেট ওয়ার্ড ভুল।",
        suspended: "এই অ্যাকাউন্ট স্থগিত। সাপোর্টের সঙ্গে যোগাযোগ করুন।",
        net: "সার্ভারে পৌঁছানো যাচ্ছে না। সংযোগ দেখে আবার চেষ্টা করুন।",
        fail: "কিছু একটা ভুল হয়েছে। আবার চেষ্টা করুন।",
      },
    };
    var lang = document.documentElement.lang === "bn" ? "bn" : "en";
    var t = function (k) {
      return T[lang][k];
    };
    var store = {
      set: function (k, v) {
        try {
          localStorage.setItem(k, v);
        } catch (e) {}
      },
    };
    function paint() {
      document.documentElement.lang = lang;
      document.querySelectorAll("[data-i]").forEach(function (e) {
        e.textContent = t(e.getAttribute("data-i"));
      });
      document.querySelectorAll("[data-p]").forEach(function (e) {
        e.placeholder = t(e.getAttribute("data-p"));
      });
      document.querySelectorAll(".eye").forEach(function (b) {
        b.setAttribute(
          "aria-label",
          t(b.classList.contains("on") ? "hide" : "show") +
            " " +
            t(b.getAttribute("data-for") === "pw" ? "pw" : "secret").toLowerCase(),
        );
      });
      document.title = lang === "bn" ? "অ্যাডবানাও – অ্যাডমিন সাইন-ইন" : "AdBanao – Admin sign in";
    }
    function mark(id, errId, msg) {
      $("#" + id).classList.toggle("bad", !!msg);
      $("#" + errId).textContent = msg || "";
      return !msg;
    }
    $("#langBtn").addEventListener("click", function () {
      lang = lang === "bn" ? "en" : "bn";
      store.set("adbanao-lang", lang);
      ["xEmail", "xPw", "xForm"].forEach(function (i) {
        $("#" + i).textContent = "";
      });
      paint();
    });
    $("#themeBtn").addEventListener("click", function () {
      var r = document.documentElement,
        n = r.dataset.theme === "dark" ? "light" : "dark";
      r.dataset.theme = n;
      store.set("adbanao-theme", n);
    });
    document.querySelectorAll(".eye").forEach(function (b) {
      b.addEventListener("click", function () {
        var i = $("#" + b.getAttribute("data-for")),
          show = i.type === "password";
        i.type = show ? "text" : "password";
        b.classList.toggle("on", show);
        paint();
      });
    });
    $("#form").addEventListener("submit", function (e) {
      e.preventDefault();
      var email = $("#email").value.trim(),
        pw = $("#pw").value,
        secret = $("#secret").value;
      $("#xForm").textContent = "";
      var a = mark("email", "xEmail", /^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$/.test(email) ? "" : t("eEmail"));
      var b = mark("pw", "xPw", pw ? "" : t("ePw"));
      var c = !!secret;
      $("#secret").classList.toggle("bad", !c);
      if (!c) $("#xForm").textContent = t("eSecret");
      if (!(a && b && c)) {
        (!a ? $("#email") : !b ? $("#pw") : $("#secret")).focus();
        return;
      }
      var btn = $("#go");
      btn.disabled = true;
      btn.textContent = t("wait");
      window.AdBanaoAuth.adminLogin(email, pw, secret).then(
        function () {
          window.location.href = "/next/admin";
        },
        function (err) {
          btn.disabled = false;
          btn.textContent = t("go");
          $("#secret").value = "";
          $("#xForm").textContent =
            err.status === 401
              ? t("bad")
              : err.status === 403
                ? t("suspended")
                : err.status === 0 || /reach/i.test(err.message)
                  ? t("net")
                  : t("fail");
        },
      );
    });
    paint();
  })();
}
