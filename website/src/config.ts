export const SITE = 'https://deprecify.pages.dev';
export const REPO = 'https://github.com/Deprecify-Labs/deprecify';
export const ISSUES = `${REPO}/issues/new`;
export const REPORT_WEAKNESS = `${REPO}/security/advisories/new`;
export const RESULTS = `${REPO}/blob/main/benchmarks/RESULTS.md`;
export const LIMITATIONS = `${REPO}/blob/main/docs/LIMITATIONS.md`;
export const CHANGELOG = `${REPO}/blob/main/CHANGELOG.md`;
export const LICENCE = `${REPO}/blob/main/LICENSE`;
export const INSTALL = 'pipx install deprecify';

// Counted from the code (tests/test_website_data.py checks them).
export const STATS = {
  providers: 108,
  deprecations: 153,
  kbProviders: 19,
  retiredModels: 330,
  recipes: 8,
} as const;
