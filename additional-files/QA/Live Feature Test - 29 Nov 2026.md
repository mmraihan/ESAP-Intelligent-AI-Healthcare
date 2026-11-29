# Live feature test: rasdiya.health, 29 Nov 2026

*This is a list of problems; nothing was fixed. Production, after the Rasdiya release (frontend `index-BWTm7YI_.js`, backend deployed 29 Nov).*

## How it was tested

- **Real browser** (Chromium, Playwright) against https://rasdiya.health and https://api.rasdiya.health.
- **Three full crawls:**
  - English desktop (1366 px): 366 page visits.
  - Arabic desktop (1366 px): 366 page visits.
  - English mobile (390 px): 123 page visits.
- **Roles:** every public page, plus each of the 15 demo roles signed in (7 clinical, 5 hospital admin, Super Admin, patient, solo clinician). For each role the crawl visited its own screens, then tried other roles' screens.
- **Checks on every page:** script errors, console errors, failed API calls, sideways overflow, broken text (undefined / NaN / [object Object] / Invalid Date), and old names ("ESAP Clinical AI", care.esap.ai).
- **Flows clicked through:**
  - one-click demo sign-in
  - admitting a sample patient and running the assessment
  - the results screen
  - the clinician assistant
  - the patient assistant (EN and AR)
  - sign-out
- **/product:** scrolled through at 3 sizes and languages.

## Result: what works ✅

| Area | Result |
|---|---|
| Sign-in, all 15 roles | ✅ Each lands on its own home (physician → worklist, charge nurse → roster, case manager → discharge, IT admin → integrations, privacy officer → audit, billing → billing, auditor → usage, Super Admin → ops fleet, patient → patient home) |
| One-click demo sign-in (/demo-role) | ✅ 8 role buttons + solo; physician → /doctor/worklist |
| Role separation in the UI | ✅ Every attempt to open another role's area (admin, ops, nurse, patient, doctor results) sent the user back to their own home. No hospital admin role could open a patient's results page. |
| Script errors | ✅ **0** across 855 page visits (EN, AR, mobile) |
| Failed API calls | ✅ None, apart from the intended ones (bogus invite / verify tokens, the 404 test page) and B3 below |
| Mobile 390 px | ✅ No sideways overflow on any page |
| Arabic | ✅ `lang="ar" dir="rtl"`, no overflow, no English left in page content checked by the crawl |
| Old name / old domain | ✅ No "ESAP Clinical AI" and no "care.esap.ai" on any page |
| Admit + assess (solo account, Cardiac · 68M sample) | ✅ 9 s from click to results. Mortality 1.2%, ICU 15%, LOS 0.73–18.35 d, each labelled "Calibrated" + "AI-generated"; "Admission data only" chip; Acknowledge, Release, Export and Ask buttons present |
| Clinician assistant | ✅ Captured age, sex, ED, BP, HR, 3 labs. HR is labelled "recorded, not used by the models" and labs are flagged for confirmation. |
| Patient assistant EN chest pain | ✅ Emergency message with 997, no risk score |
| Patient assistant AR "ألم في الصدر" | ✅ Arabic emergency message with 997 |
| Sign-out | ✅ Clears the session; /patient/home then goes to /login |
| **/product** | ✅ Loads in about 3.8 s and returns 200. 0 errors, 0 broken images, 0 overflow at 1366 and 390 px. All sections appear on scroll in EN and AR. h1 "One admission, start to finish." / "تنويم واحد، من البداية إلى النهاية." |

## Problems found

| # | Severity | Problem | Where / evidence |
|---|---|---|---|
| L1 | 🔴 High | **The Arabic patient assistant misses common phrasings** (confirmed in the browser). "عندي ألم شديد في الصدر ولا أستطيع التنفس" gets no 997, and the reply is in English: "I couldn't pick anything out of that yet. Could you tell me how old you are?" | Patient → assistant, Arabic. Same as N1 / B2 in the earlier reports. |
| L2 | 🔴 High | **`/explain` returns raw risk scores to patients, nurses and pharmacists** (API, found earlier today). The UI doesn't show it, but the API allows it. | B1 in `Pre-deploy Test - 29 Nov 2026.md` |
| L3 | 🟠 Medium | **Free-plan results look broken instead of saying "not in your plan".** On the solo (Free) account, "Likely concurrent conditions" shows "M-01 · top 0 of ~502 CCSR categories" with an empty list. "30-day readmission" shows "—", "suppressed", "not estimated" and still a green **"Calibrated"** chip. The Free plan includes only M-02, M-03 and M-05, so these cards should say the model is not in the plan, and a card with no estimate should not say "Calibrated". | /doctor/encounters/enc_6f0e687c8d/results (solo) |
| L4 | 🟡 Low | **Sample patients leave MRN empty**, and MRN is required, so "Admit & run assessment" does nothing until it is typed. On first try nothing happened for 60 s. | /doctor/encounters/new → Load a sample patient |
| L5 | 🟡 Low | **Old name still in live plan data** (the database was seeded before the rename): "A single clinician trying ESAP on their own cases.", "ESAP-to-ESAP only", "TEFCA + ESAP fast path". It shows wherever plans are listed (bootstrap `plans`). | Needs the 3 plan strings updated in the production DB, or a reseed of the plans only |
| L6 | 🟡 Low | **Browser-tab titles stay English in Arabic** on every page, e.g. "Decision support at hospital intake · Rasdiya", "Account and security · Rasdiya". | All pages, AR |
| L7 | 🟡 Low | **Arabic /product "Five layers" diagram:** the label "01 الاستقبال عند t₀" overlaps the description text of layer 02. | /product, AR, 1366 px |
| L8 | 🟡 Low | **Internal "Coverage" screen map links to `/invite/demo`**, which the API answers with 404 ("invalid invite"). Only admin/ops roles can reach it. | `apps/design/CoveragePage.tsx:24` |
| L9 | ⚪ Info | `/` and `/product` are the same page, and both set canonical to `https://rasdiya.health/`. That is fine for SEO; noting it in case /product should have its own canonical. | |
| L10 | ⚪ Info | Hospital admin and Super Admin accounts still sign in with the public demo password (#1, by decision). | |

## Test data left on production

- Solo account (QA Solo Tester 2): encounter `enc_6f0e687c8d` "QA synthetic test 29 Nov" (MRN QA-2911), one assessment, and one clinician-assistant chat. This tenant is isolated from St. Yves.
- Patient Delia Salib: 3 assistant chats (EN chest pain, AR ×2).
- The crawl only opened pages and did not submit forms, apart from sign-in and the flows above.
