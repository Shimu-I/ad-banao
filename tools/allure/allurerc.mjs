// Allure 3 settings for the evidence site (P1-18); scripts/evidence_site.py runs `allure generate` from the repo root.
// The "allure2" plugin is the one that honours ALLURE_NO_ANALYTICS (the others always embed a Google Analytics tag),
// and singleFile inlines the data so the report opens from disk without a server.
export default {
  name: "AdBanao tests",
  historyPath: "reports/allure-history.jsonl",
  historyLimit: 20,
  plugins: {
    allure2: { options: { singleFile: true, reportName: "AdBanao tests" } },
  },
};
