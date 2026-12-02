# Feature test: rasdiya.health, 30 Nov 2026

*This is a list of problems; nothing was fixed. Production is the same build that was tested on 29 Nov (frontend `index-BWTm7YI_.js`, backend `260fb42`); the 30 Nov sign-up, /ops and Riyadh-time changes are not live yet. New problems are G1–G8. The 29 Nov items (F1–F17 in `All Feature Test - 29 Nov 2026.md`, L1–L10 in `Live Feature Test - 29 Nov 2026.md`) were rechecked; their status is at the end.*

## How it was tested

1. **Full crawl in a real browser** (Chromium):
   - English, 1366 px: 456 page visits.
   - Arabic, 1366 px: 456 page visits.
   - English, 390 px (mobile): 207 page visits.
   - Every public page, plus all 15 demo identities signed in, each visiting its own screens and then trying other roles' screens.
   - Checks on every page: script errors, console errors, failed calls, sideways overflow, broken text, old names.
2. **Click every control.** Each of the 15 identities clicked every button, tab, switch and checkbox on each screen in its menu. Writes were blocked in the browser and logged. This covered **157 screens and 1,311 controls**.
3. **Role × route sweep (API).** 15 identities × 83 read routes = 1,245 calls, compared one by one with the 29 Nov results.
4. **Public features in both languages.** These were not covered on 29 Nov:
   - waitlist form (validation, consent, submit, duplicate)
   - sign-in errors
   - forgot password
   - reset password with a bad token
   - language and theme switches
   - mobile menu
   - every button on the public pages
   - every link and image on the public pages
5. **Site checks:** security headers, robots.txt, sitemap, link preview tags, the old care.esap.ai address, and the manager's pending follow-ups.

## Result: what works ✅

| Area | Result |
|---|---|
| Sign-in, all 15 roles | ✅ Each lands on its own home. No role reached another role's admin, ops or patient screens. |
| Page health | ✅ **0** script errors and **0** console errors across 1,119 crawl visits and 1,311 clicked controls (EN, AR, mobile). The only failed calls are the deliberate bogus-token pages and L8. |
| Mobile 390 px | ✅ No sideways overflow on any page. The mobile menu opens, lists all links, closes on Esc, and has no overflow (EN and AR). |
| API permissions | ✅ All 1,245 read calls return the same status as on 29 Nov; no route changed. |
| Waitlist form | ✅ Validation works for required fields, a bad email and missing consent. Submit → 201: "You are on the list. Your place: #2". Sending the same email again does not create a second entry. |
| Sign-in errors | ✅ An empty submit shows "Enter your work email and password". A wrong password shows "Email or password is incorrect" and does not say whether the account exists. |
| Forgot password | ✅ The reply is neutral ("If that address has an account…"), and EN and AR both show the 60-minute note. |
| Reset password | ✅ Without a token, the page says it needs the link from the email. A bad token gives "This reset link has expired or has already been used". |
| Language switch | ✅ The EN / العربية buttons switch `lang`/`dir` and the choice carries to other pages. |
| Theme switch | ✅ Light, Dark and System all apply and are remembered. |
| Old address | ✅ care.esap.ai sends you to rasdiya.health, and sign-in works there. |
| Security headers (website) | ✅ CSP, HSTS (preload), X-Frame-Options DENY, nosniff, Referrer-Policy and Permissions-Policy are all set. Plain http redirects to https. |
| CORS | ✅ The API refuses preflight requests from other origins (400). |
| robots.txt / sitemap | ✅ Present. Signed-in areas are disallowed. |
| Branding | ✅ No "ESAP Clinical AI" or care.esap.ai on any page. |

## Problems found (new)

| # | Severity | Problem | Where / evidence |
|---|---|---|---|
| G1 | 🟠 Medium | **Hand-typed test data on the shared St. Yves demo, visible to every visitor.** The demo is public (/demo-role), so prospects see this on the worklist:<br>• patient **"mub"** with a **personal Gmail address in the MRN field** (`atik@…`, created 12 Nov by the demo physician);<br>• patient "delia.salib@example.com" (F15);<br>• 7 of the physician's 18 encounters have junk bed values: "-", "d", "e", "dd", "ff", "�", "4--16". The worklist then shows "4--20 · admitted…".<br>The intake form accepts any text for MRN and Bed, including an email address. | `enc_984ea7c509` (bed "d"), `enc_ff9e132d21`. `GET /encounters` as `amara.okonkwo`. Worklist, location column. |
| G2 | 🟡 Low | **In Arabic, server error messages show in English.** The Arabic sign-in page shows "تعذّر تسجيل الدخول" followed by "Email or password is incorrect." The Arabic reset page shows "لم ينجح ذلك" followed by "This reset link has expired or has already been used. Ask for a new one." | /login with a wrong password; /reset-password with a bad token (AR) |
| G3 | 🟡 Low | **Working pages have the browser-tab title "Page not found · Rasdiya".** Each page itself loads correctly. | /demo-role ("Sign in as any role"), /billing/success, /verify-email |
| G4 | 🟡 Low | **One tab title for a whole area.** All 13 admin screens are titled "Hospital admin · Rasdiya". Likewise, all 12 ops screens are "Platform operations", all 9 patient screens "Patient portal", and all 5 nursing screens "Nursing". Tabs and browser history can't be told apart. Clinician screens have their own titles. | /admin/*, /ops/*, /patient/*, /nurse/* |
| G5 | 🟡 Low | **The theme ignores the visitor's system setting on the first visit, and the System button's label is wrong.** With the computer set to light, the first visit stores and shows **Dark**. The System button then reads "Follow the operating system (**currently Dark**)", but choosing it turns the page light. | Any page, new visitor, OS in light mode |
| G6 | 🟡 Low | **Footer and mobile-menu links for signed-out visitors go to the sign-in page:** "How to read a result" (/help), "Model basis" (/models) and "Your data rights" (/patient/sharing). | Public footer, mobile menu |
| ~~G7~~ | — | **Withdrawn: not a bug.** Both switches are `role="radiogroup"` with `aria-checked` on each option, which screen readers announce. The test only looked for `aria-pressed`. | `i18n/index.tsx`, `ThemeToggle.tsx` |
| G8 | ⚪ Info | **The API sends no Strict-Transport-Security header** (the website does, with preload). /product is not in sitemap.xml, and hreflang lists only `en`. | `GET https://api.rasdiya.health/healthz` headers; `/sitemap.xml` |

## Fix status (developer, 30 Nov 2026)

**All of the fixes below went live on 30 Nov 2026** (commit da221ff). The website was pushed and the backend deployed (server backup `esap-backend-backup-20261130`). On production, `/signup` opens the waitlist, the API refuses sign-up (403) and sends HSTS, and the tab titles are fixed. The G1 records already on production are not changed yet.

| # | Fix | Where | Live when |
|---|---|---|---|
| G1 | **Form and API now refuse bad identifiers:**<br>• MRN: letters, digits and `- . / _` only, with no spaces or "@";<br>• name: must contain letters and no "@";<br>• bed: starts and ends with a letter or digit, with no doubled separators.<br>The form shows the problem on the field and won't admit until it is fixed. **The existing records on production are not changed yet**; cleaning them needs a decision (see below). | `backend/app/routers/clinical_ops.py`, `frontend/src/lib/patientIds.ts`, `IntakePage.tsx` | Push + backend deploy |
| G2 | Arabic pages now translate the API's messages: wrong password, lockout (keeping the minutes), suspended account, expired reset link, sign-up paused, invite and confirmation links, session ended, and idle sign-out. Any message without a translation still shows as sent. | `i18n/index.tsx` (`tServer`), `ar-site.ts`, the auth pages | Push |
| G3 | /demo-role → "Sign in as any role", /billing/success → "Payment received", /verify-email → "Verify your email" | `lib/pageMeta.tsx` | Push |
| G4 | Every admin, ops, patient and nursing screen has its own title, matching its menu label. | `lib/pageMeta.tsx` | Push |
| G5 | The System option (header and patient Settings) now names the OS setting, not the theme on screen. **Starting dark on the first visit is deliberate** (stated in `ThemeProvider.tsx`) and is unchanged. | `ThemeToggle.tsx`, `ThemeProvider.tsx`, `PatientSettings.tsx` | Push |
| G6 | Signed-out visitors get public pages: "How to read a result" → /faq#how-accurate, "Model basis" → /evidence, "Your data rights" → /privacy#rights. Signed-in users keep the original links. | `apps/site/SiteLayout.tsx` | Push |
| G8 | The API sends `Strict-Transport-Security: max-age=63072000; includeSubDomains` when served over https (`ESAP_COOKIE_SECURE`). The website's HSTS already covers subdomains, so this is extra protection. The sitemap is unchanged on purpose: /product's canonical is `/`, and there are no Arabic URLs to list in hreflang. | `backend/app/main.py` | Backend deploy |
| L6 | Fixed with G3/G4: tab titles are in Arabic on the Arabic pages. The clinical consoles stay English by design. | `lib/pageMeta.tsx`, `ar-site.ts` | Push |

**Checks:**
- Backend tests: 415 pass, including 23 new in `tests/test_qa_30nov.py`.
- Website tests: 237 pass, including 28 new in `src/qa30nov.test.tsx`.
- The TypeScript check has no errors, and the website builds.

## Manager follow-ups: still not live (expected)

These are built but wait for the next release. They behave as follows on production today:

| Item | Live today |
|---|---|
| Sign-up on hold | /signup still shows the sign-up form. "Try it free" (header), "Start free" (/pricing) and "Create an individual account" (/login) still open /signup. |
| /ops → /ops/fleet | /ops shows "This screen does not exist". |
| Retention "Last run" in Riyadh time | With the browser in New York time, /admin/audit shows "Last run 30 Nov 2026 · 01:20", which is browser time with no Riyadh label (09:20 in Riyadh). |
| QA incident inc_ba2cd44f | Open, waiting for QA. |

## 29 Nov items: status today

The build is unchanged, so every item is still open. Items marked "rechecked" were tested again today; the rest need writes to retest and were not repeated.

| # | Status 30 Nov |
|---|---|
| F1, F2: release before acknowledgement / by a staff nurse | Open (code unchanged; not re-run) |
| F3: auditor can escalate | Open. Rechecked: it passes the role check (422 on a bad urgency). The click test also logged an Escalate write from the pharmacist and case manager screens today; please confirm those roles should escalate. |
| F4: admin roles can close patient requests | Open (code unchanged) |
| F5: charge nurse Export → 403 | Open. Rechecked: 403 "needs one of: export:phi". |
| F6: Arabic red flags (symptom form) | Open (code unchanged) |
| F7: auditor and pharmacist see all encounters | Open. Rechecked: both now get 45 encounters. |
| F8, F9, F11, F13, F16 | Open (code unchanged) |
| F10: role-mapping settings 500 | Open. Rechecked: 500. |
| F12: unknown checkout → 502 | Open. Rechecked for all 14 signed-in roles. |
| F14: /docs and openapi.json public | Open. Rechecked: both 200. |
| F15: patient named with an email | Open. Rechecked; now part of G1. |
| F17: patient can read plan catalogue with "$18,500" | Open. Rechecked. |
| L1: Arabic patient assistant | Open (code unchanged) |
| L2: `/explain` raw scores | Open (code unchanged) |
| L3: Free-plan result cards | Open (code unchanged) |
| L5: "ESAP" in plan text | Open. Rechecked: "A single clinician trying ESAP on their own cases.", "ESAP-to-ESAP only", "TEFCA + ESAP fast path". |
| L6: English tab titles in Arabic | Open. Rechecked: all 456 AR visits have English titles. |
| L8: Coverage map → /invite/demo 404 | Open. Rechecked: the 4 admin roles still hit it. |
| L4, L7, L9, L10 | Open (unchanged) |

## Test data left on production

- **Waitlist:** one entry `wl_a408e901af`, "QA synthetic test 30 Nov", `qa-waitlist-30nov@esap-qa.example`, organisation "QA synthetic test org". Submitted twice but stored once. It can be removed from /ops/waitlist.
- **Forgot password** was requested for `qa-bogus-forgot@esap-qa.example`, which has no account and is on a test domain, so nothing was sent.
- **Failed sign-ins:** 2 attempts for `qa-bogus-login@esap-qa.example`, which has no account.
- **No other writes.** The crawls and the click test blocked or skipped every write. The API sweep used only reads, plus the refused or invalid calls listed above (403 / 422 / 500), which stored nothing.
