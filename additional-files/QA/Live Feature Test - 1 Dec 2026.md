# Live feature test: rasdiya.health, 1 Dec 2026

*This is a list of problems; nothing was fixed. Production is commit `da221ff` (frontend `index-TuCNlkUs.js`, backend deployed 30 Nov). The fixes for F1–F17 are written and tested locally but are **not deployed**, so every F item below is still live. New problems are H1–H7. Earlier items (F, G, L) were rechecked; their status is at the end.*

## How it was tested

1. **Full crawl in a real browser** (Chromium). It covered every public page plus all 15 identities, each visiting its own screens and then trying other roles' screens.

   | Run | Page visits |
   |---|---|
   | English, 1366 px | 454 |
   | Arabic, 1366 px | 454 |
   | English, 390 px (mobile) | 293 |

2. **Click every control.** Each of the 15 identities clicked every button, tab, switch and checkbox on each screen in its menu. When a click opened a dialog, the test also clicked the dialog's main button. Writes were blocked in the browser and logged, then compared with what the server allows. Coverage: **157 screens, 1,311 controls**.
3. **Role × route sweep (API).** 15 identities × 123 routes = **1,845 calls**:
   - read routes, with real IDs;
   - write routes, with made-up IDs only.
   
   Each call was compared with its 29 Nov result.
4. **Public features in both languages:**
   - waitlist page
   - sign-up (now paused)
   - sign-in errors
   - forgot password
   - reset password (with no token, and with a bad one)
   - verify email
   - mobile menu
   - every button, link and image on the public pages
5. **Targeted rechecks of open items.** These used only reads, or calls the server refuses before saving anything (bad urgency, nothing assessed, wrong format).
6. **Site checks:**
   - security headers on the website and the API
   - http → https
   - the old care.esap.ai address
   - robots.txt and sitemap
   - CORS

## Result: what works ✅

| Area | Result |
|---|---|
| Sign-in, all 15 roles | ✅ Each role lands on its own home. Across 1,201 crawl visits, no role reached another role's admin, ops, patient or clinician screens. |
| Page health | ✅ **0** script errors and **0** console errors across all crawl visits and the 1,311 clicked controls. The only failed calls were the deliberately bogus links (404 page, bad invite and caregiver tokens, bad verify token) and L8. |
| Mobile 390 px | ✅ No sideways overflow on any page. The mobile menu opens, shows the new public links and closes on Esc (EN and AR). |
| API permissions | ✅ All 1,845 calls return the same status as on 29 Nov; no route changed. |
| Sign-up hold (30 Nov release) | ✅ /signup opens the waitlist. The API refuses sign-up with 403: "Sign-up is paused for now. Please join the waitlist…". The login page says "Sign-up is paused. Join the waitlist". |
| Sign-in errors | ✅ A wrong password shows "Email or password is incorrect" and doesn't reveal whether the account exists. **In Arabic, the message is now translated** (G2 fixed). |
| Forgot password | ✅ The reply is neutral, with the 60-minute note, in EN and AR. |
| Reset password | ✅ Without a token, the page explains that it needs the emailed link and disables the button. A bad token gives "This reset link has expired…", translated in AR. |
| Tab titles (G3, G4) | ✅ /demo-role, /billing/success and /verify-email have the right titles. Every admin, ops, patient and nursing screen has its own title. |
| Public links (G6) | ✅ For signed-out visitors, the footer and mobile menu now go to /faq#how-accurate, /evidence and /privacy#rights. |
| API HSTS (G8) | ✅ `Strict-Transport-Security: max-age=63072000; includeSubDomains` |
| Website security headers | ✅ CSP, HSTS with preload, X-Frame-Options DENY, nosniff, Referrer-Policy and Permissions-Policy are all set. http redirects to https (308). |
| Old address | ✅ care.esap.ai/login redirects (308) to rasdiya.health/login. |
| CORS | ✅ The API refuses preflight requests from other origins (400). |
| robots.txt / sitemap | ✅ Present. Signed-in areas and /reset-password are disallowed. |
| Arabic /product "Five layers" (L7) | ✅ The layer labels no longer overlap the text. |

## Problems found (new)

| # | Severity | Problem | Where / evidence |
|---|---|---|---|
| H1 | 🔴 High | **The IT Admin can switch off clinical safety controls:**<br>• "Require attending co-sign" for residents<br>• "Break-glass needs a second approver"<br>• "Allow ESAP break-glass"<br>• "Nurses can see risk summaries"<br>These are stored in the `org` settings, which anyone with `tenant:manage` can write, and the IT Admin holds `tenant:manage` (full). The switches are shown to the IT Admin on /admin/roles and work. This is the same gap as Bug 28 (IT Admin inviting a physician): the title-to-clinical-role mapping is already "reserved to the Hospital Admin", but these switches are not. **The local F1–F17 fixes do not cover this.** | The click test logged `PUT /settings/org` from the IT Admin's On/Off switches on /admin/roles. Live `bootstrap` matrix: `it_admin` `tenant:manage = full`. Code: `backend/app/routers/settings.py` `SCOPE_PERMISSIONS["org"] = ("tenant:manage", "tenant:manage")`. Not changed during the test (current values: co-sign on, second approver on, ESAP break-glass off). |
| H2 | 🟠 Medium | **"Discharge" closes an encounter in one click, with no confirmation, and it can't be undone.** The button is a small ghost button inside a clickable table row on the discharge-planning list. There is no reopen route, and a closed encounter cannot be acknowledged afterwards (409). | /doctor/discharge as physician, NP/PA or resident. The click test logged `POST /encounters/{id}/close` straight from the button, with no dialog. `DischargePlanningPage.tsx:79-85` |
| H3 | 🟡 Low | **Retention "Run now" deletes records with one click, with no confirmation.** It runs the hospital's purge immediately. | /admin/audit as Hospital Admin or Privacy Officer. Logged `POST /admin/retention/run` with no dialog. `RetentionCard.tsx:57` |
| H4 | 🟡 Low | **More test data on the public St. Yves demo than G1 listed.** Besides "mub" (a personal Gmail address in the MRN, `enc_984ea7c509`) and "delia.salib@example.com" (`enc_ff9e132d21`), the physician's worklist also shows:<br>• **"mubasshir"** (`enc_7c5e94d202`, 3 Oct, closed)<br>• **"Atik 2"** (`enc_96ca99054f`, 30 Sep)<br>• **"Test2"**, MRN **"2"**, bed "—" (`enc_37c34357e9`, 30 Sep)<br>The seeded encounters `enc_1000`–`enc_1030` (7 patients) have beds "4--10" to "4--30", with a doubled dash. These come from the seed data, not from typing. | `GET /encounters` as `amara.okonkwo`. The new MRN and bed checks (G1) stop new entries but don't clean these. |
| H5 | 🟡 Low | **Some Arabic pages still have English tab titles** (L6 was marked fixed):<br>• public: /caregiver/accept ("Carer access"), /billing/success ("Payment received"), /demo-role ("Sign in as any role") and the not-found page<br>• patient: /support ("Help and support")<br>Staff screens are English by design. | Arabic crawl, 454 visits |
| H6 | ⚪ Info | **The patient's sharing list uses an abbreviation:** "ends in 27 d". The patient portal otherwise writes out words. | /patient/sharing (EN). `PatientSharing.tsx:145` uses `ago()` |
| H7 | ⚪ Info | **Old QA data on production:**<br>• incident `inc_ae8bb8cf` "QA synthetic test 29 Nov - breach timer check" is still **open** (its breach timer is running);<br>• waitlist entry `wl_a408e901af` (QA, 30 Nov);<br>• the F11 leftovers in St. Yves settings (`roles.job_title_map: null`, `org.qa_unknown_key_test: null`).<br>An older waitlist entry with a personal Gmail address (`wl_bc7e79b8a1`, 21 Oct) is also there. | /ops/incidents, /ops/waitlist, `GET /settings/roles`, `GET /settings/org` |

## Earlier items: status today

Rechecked = tested again today on production. The code for the F items is fixed locally (30 Nov) but not deployed.

| # | Status 1 Dec |
|---|---|
| F1: release before acknowledgement | 🔴 Open. Code unchanged on production. Not re-run, because it needs a real release. |
| F2: staff nurse can release | 🔴 Open. Rechecked: the nurse passes the role and scope checks and stops only at 409 "Nothing has been assessed". |
| F3: auditor can escalate | 🟠 Open. Rechecked: the auditor, **pharmacist and case manager** all pass the role check (422 on a bad urgency). Their Results screens show an "Escalate" button. **The local fix blocks only the auditor**; please confirm whether the pharmacist and case manager should escalate. |
| F4: admin roles can close patient requests | 🟠 Open. The click test logged "Handled" → `POST /requests/{id}/status` from the Hospital Admin, IT Admin, Privacy Officer and auditor. |
| F5: charge nurse Export → 403 | 🟠 Open. Rechecked: 403 "needs one of: export:phi". The button is still shown. |
| F6: Arabic red flags (symptom form) | 🟠 Open. Code unchanged. Not re-run (it would save a form). |
| F7: auditor and pharmacist see every encounter | 🟠 Open (decision needed). Rechecked: the auditor, pharmacist and case manager each get 45 encounters; the staff nurse gets 17. |
| F8, F9: vitals on closed encounter; repeat acknowledge | 🟡 Open. Code unchanged. Not re-run. |
| F10: role-mapping settings 500 | 🟡 Open. Rechecked: 500 "Unexpected server error". Nothing was stored. |
| F11: unknown settings keys stored | 🟡 Open. The 29 Nov leftovers are still there (H7). |
| F12: unknown checkout → 502 | 🟡 Open. Rechecked for all 14 signed-in roles. |
| F13: "bundled dataset" message | 🟡 Open. Seen today on every failed save. |
| F14: /docs and openapi.json public | ⚪ Open. Rechecked: both 200. |
| F15: patient named with an email | Now part of H4 |
| F16: "icu" lower case | ⚪ Open. Code unchanged. Not re-run. |
| F17: patient can read plan catalogue | ⚪ Open. Rechecked: 200, including "$18,500". |
| G1: bad identifiers | Form and API checks are live. The old records are still there, and there are more of them (H4). |
| G2: English API messages on Arabic pages | ✅ Fixed (sign-in and reset messages are now Arabic) |
| G3, G4: tab titles | ✅ Fixed (some Arabic pages remain, see H5) |
| G5: theme on first visit | Not rechecked (the 30 Nov change was to the label only) |
| G6: public footer links | ✅ Fixed |
| G8: API HSTS | ✅ Fixed |
| L1: Arabic patient assistant | 🔴 Open. Code unchanged. Not re-run. |
| L2: `/explain` returns raw scores | 🔴 Open. Rechecked: `POST /explain` returns 200 with the probability to the **patient**, staff nurse and pharmacist. |
| L3: Free-plan result cards | 🟠 Open. Code unchanged. |
| L4: sample patients leave MRN empty | 🟡 Open. Code unchanged. |
| L5: "ESAP" in plan text | 🟡 Open. Rechecked in `bootstrap`: "A single clinician trying ESAP on their own cases.", "ESAP-to-ESAP only", "TEFCA + ESAP fast path", and the Super Admin blurb "ESAP platform staff…". |
| L6: English titles in Arabic | Mostly fixed. The rest is H5. |
| L7: Arabic /product diagram overlap | ✅ Fixed |
| L8: Coverage map → /invite/demo 404 | 🟡 Open. Rechecked: the 4 admin roles still hit 404. |
| L9, L10 | Unchanged (info / by decision) |

## Test data left on production

- **None added.** The crawls and the click test blocked every write. The API sweep used reads, plus writes with made-up IDs only. The rechecks used only calls the server refuses before storing anything (403, 409, 422, and the 500 in F10).
- **Failed sign-ins:** 2 attempts (EN and AR) for `qa-bogus-login@esap-qa.example`, which has no account.
- **Forgot password:** 2 requests for `qa-bogus-forgot@esap-qa.example`. No account exists, so nothing was sent.
- **Sign-up:** 1 attempt with `qa-bogus-signup@esap-qa.example`, refused (403, sign-up paused).
