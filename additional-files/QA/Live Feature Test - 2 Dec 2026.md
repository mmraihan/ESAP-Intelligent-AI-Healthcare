# Feature test: live site and local build, 2 Dec 2026

*This is a list of problems; nothing was fixed. Two things were tested:*

- *the **live site**, rasdiya.health;*
- *the **local build** of the uncommitted F1–F17 fixes, running on this machine.*

*Production has not changed since 1 Dec (website still `index-TuCNlkUs.js`, last modified 30 Nov; backend still serves `/docs`), so every open item from 1 Dec is still live.*

## Part 1: live site (rasdiya.health)

### How it was tested

The same suite as on 1 Dec:

| Check | Size |
|---|---|
| Browser crawl, English, 1366 px | 465 page visits |
| Browser crawl, Arabic, 1366 px | 465 page visits |
| Browser crawl, mobile 390 px | 333 page visits |
| Click every control, all 15 identities | 157 screens, 1,310 controls |
| Role × route API sweep | 1,845 calls, compared with 1 Dec |
| Public features (EN and AR), rechecks of open items, site checks | as on 1 Dec |

Writes were blocked in the browser. The API sweep used made-up IDs, and the rechecks used only calls the server refuses before storing.

### Result

| Area | Result |
|---|---|
| Sign-in, all 15 roles | ✅ Each role lands on its own home, in all three crawls. No role reached another role's screens. |
| API permissions | ✅ No route changed status since 1 Dec. The only differences were the short outage below. |
| Mobile 390 px | ✅ No sideways overflow on any page. |
| Public features | ✅ Same as 1 Dec: waitlist, paused sign-up (403), sign-in errors, forgot and reset password, verify email, all in EN and AR. |
| Page health | ✅ No script errors. The only failed loads are the deliberate bogus links, L8 (`/invite/demo` 404) and the outage below. The aborted `final-logo.svg` requests are the crawler leaving a page before the logo loads, also seen on 1 Dec. |

### New today

| # | Severity | Problem | Evidence |
|---|---|---|---|
| H8 | 🟡 Low | **The API went down briefly during the test.** For a short time the API returned **502 Bad Gateway** with no CORS headers, so the browser reported CORS errors.<br>• Signed out: `GET /settings/plan_catalog`, `/settings/patient_prefs`, `/requests`, `/requests/destination` and `POST /requests/{id}/status` got 502 instead of 401.<br>• Signed in: the staff nurse's `/nurse/my-patients` and `/help` lost data (encounter assessments, patient submissions, `whoami`, `model_display`, announcements).<br>• The mobile crawl stopped at a sign-in, and the Hospital Admin and Privacy Officer click runs stopped early. All three were re-run and finished normally.<br>A minute later all of these calls answered normally (401). Cause unknown: possibly a restart, the proxy, or load from the test itself. | `sweep.log`: 5 changes, "401 → 502"; click test console: "No 'Access-Control-Allow-Origin' header". Rechecked 3× each afterwards: 401. |

### Earlier items: status on 2 Dec (live)

| # | Status |
|---|---|
| H1: IT Admin can switch off clinical safety controls | 🔴 Open. The IT Admin still has `tenant:manage` = full. The On/Off switches on /admin/roles and /admin/org still send `PUT /settings/org`. |
| H2: "Discharge" closes an encounter with no confirmation | 🟠 Open. Still sends `POST /encounters/{id}/close` with no dialog (physician, NP/PA, resident). |
| H3: Retention "Run now" with no confirmation | 🟡 Open. Still sends `POST /admin/retention/run` with no dialog (Hospital Admin, Privacy Officer). |
| H4: test data on the St. Yves demo | 🟡 Open. All 5 records are still there ("mub", "delia.salib@example.com", "mubasshir", "Atik 2", "Test2"), and so are the 7 beds "4--10" to "4--30". |
| H5: English tab titles on Arabic pages | 🟡 Open. /demo-role ("Sign in as any role") and /billing/success ("Payment received") are still English in AR. |
| H6: "ends in 27 d" | ⚪ Open. The mobile crawl flagged "ends in N d". |
| H7: old QA data on production | ⚪ Open. Still there: incident `inc_ae8bb8cf` (open), waitlist `wl_a408e901af` and `wl_bc7e79b8a1`, and in settings `org.qa_unknown_key_test: null` and `roles.job_title_map: null`. |
| F1–F17 | Open on production, unchanged from 1 Dec. Rechecked today: F2 (nurse passes the role check), F3 (auditor, pharmacist and case manager pass), F4 ("Handled" for auditor, IT Admin, Privacy Officer, Hospital Admin), F5 (403, button shown), F7 (45 encounters for auditor, pharmacist, case manager), F10 (500), F11 (leftovers), F12 (502 for every role), F14 (200), F17 (200). Part 2 shows how the local fixes behave. |
| L2: `/explain` returns raw scores | 🔴 Open. Still returns the probability to the patient, staff nurse and pharmacist. |
| L5: "ESAP" in plan text | 🟡 Open |
| L8: Coverage map → /invite/demo 404 | 🟡 Open. Still 404 for the 4 admin roles. |

## Part 2: local build of the uncommitted fixes

### How it was tested

- **Build:** the working tree (19 changed files) was built into a scratch folder with `VITE_API_BASE=http://localhost:8000`; `frontend/dist` was not touched. The API ran with a freshly seeded scratch database, stub models and the assistant LLM off.
- **Automated tests:**
  - frontend type check passes;
  - frontend tests: 237 passed, 9 skipped;
  - backend tests: about 393 passed, 0 failed. `tests/test_real_models.py` could not run on this machine because of a damaged local scikit-learn install (`ModuleNotFoundError … _radius_neighbors_classmode`). That is the environment, not the change.
- **Browser:**
  - crawl, English and Arabic: 451 visits each;
  - click test: 148 screens, 1,173 controls.
- **API:** each fix was exercised with real writes. That is safe here because the database is a throwaway.

### Fix results

| # | Result on the local build |
|---|---|
| F1 | ✅ Release before acknowledgement → 409. After the physician acknowledges → 200. After a resident acknowledges (awaiting co-sign) → 409 until the attending co-signs, then 200. The "Release" button follows the same rule. |
| F2 | ✅ Staff nurse release → 403 |
| F3 | ✅ Auditor escalate → 403; auditor adds a task → 403. The pharmacist and case manager can still escalate (200); **decision still needed**. |
| F4 | ✅ Tested with care-team, record-correction, record-request and account-team requests.<br>• Auditor and IT Admin: 403 on all four, and no "Handled" button.<br>• Privacy Officer: can work only record correction and record request.<br>• Hospital Admin: can work all four. |
| F5 | ✅ Charge nurse: the "Export" button is gone from /nurse/handoff |
| F6 | ⚠️ Partly. These now raise a flag:<br>• "ألم شديد في الصدر" → chest pain<br>• "لا أستطيع التنفس" and "ضيق شديد في التنفس" → trouble breathing<br>• "ما اقدر احرك يدي" → stroke signs<br>**"صعوبة كبيرة في الكلام" ("great difficulty speaking") raises nothing.** The feminine forms `كبيرة` and `كثيرة` are not in the intensity word list (`red_flags.py` `_AR_INTENSE` has `كبير` and `كثير` only). A negation ("ما عندي ألم في الصدر") correctly raises nothing. |
| F8 | ✅ Vitals on a closed encounter → 409 |
| F9 | ✅ Second acknowledge → 409 (physician). Resident acknowledges again while awaiting co-sign → 409. |
| F10 | ✅ Role mapping given as a string → 422 (was 500) |
| F11 | ✅ Unknown settings key → 422. On read, a stored null now falls back to the default, so the H7 leftovers will stop showing once this is deployed. They stay in the stored row, though. |
| F12 | ✅ Unknown checkout → 404 (was 502) |
| F13 | Not exercised (needs the API unreachable). The text change was reviewed in code. |
| F14 | Not exercised locally: docs stay on when `ESAP_COOKIE_SECURE` is off, as it is on this machine. On production HSTS is on, which uses the same switch, so `/docs` and `/openapi.json` should turn off when this is deployed. |
| F16 | Not exercised (needs real models). Reviewed in code. |
| F17 | ✅ Patient reads the plan catalogue → 403. The Super Admin can still read it (200). |

### Problems that remain in the local build

| # | Severity | Problem |
|---|---|---|
| H1 | 🔴 High | **Not covered by the fixes.** In the local build, the IT Admin turned off "Require attending co-sign" (`PUT /settings/org` → 200). The click test also logged the On/Off switches on /admin/roles and /admin/org. |
| F6a | 🟠 Medium | Arabic "صعوبة كبيرة في الكلام" (and other feminine intensity words such as `كثيرة`) still misses the stroke-signs red flag. See F6 above. |
| F3a | 🟡 Low | **The auditor's "Escalate" button is still shown on Results** (`ResultsPage.tsx:283` always passes `onEscalate`), but the server now refuses it with 403. This is the same mismatch F5 fixed for Export. |
| H2, H3 | 🟠 / 🟡 | Unchanged: "Discharge" and "Run now" still act on one click with no confirmation. |
| H5, H6 | 🟡 / ⚪ | Unchanged |

## Test data left behind

**Production:** none added. The only traces are:

- 2 failed sign-ins for `qa-bogus-login@esap-qa.example`;
- 2 forgot-password requests for `qa-bogus-forgot@esap-qa.example`;
- 1 refused sign-up for `qa-bogus-signup@esap-qa.example`.

None of these addresses has an account.

**Local:** all writes went to a scratch database in the session's temporary folder. The project's `backend/esap.db` was not touched.
