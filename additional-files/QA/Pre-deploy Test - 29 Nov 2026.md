# Pre-commit / pre-deploy test, 29 Nov 2026

*Scope: the uncommitted working tree (the Rasdiya rename: 63 code files plus docs), backend, frontend and the AI features. This list only reports problems; nothing was fixed.*

## Verdict

The rename itself is safe to commit. Every test passes, and the rename changes only visible text: no keys, header, env var, cookie or API names changed.

**Two problems exist in production already** (they are not caused by this change). They should be fixed before a pilot:

1. 🔴 **High.** `/explain` gives raw risk scores to roles that may not run assessments (B1).
2. 🔴 **High.** The Arabic red-flag check misses common phrasings (B2, same as N1 in the 29 Nov live test).

## 1. Automated tests

| Suite | Result |
|---|---|
| Backend pytest (`D:\esap-venv`, 389 tests incl. 10 real-model and 45 experimental-model) | ✅ **389 passed**, 0 failed, 0 skipped. A first run had 1 failure (`test_every_pickle_loads[M02_Mortality_full.pkl]`): Windows Application Control blocked sklearn `_kd_tree.pyd`. This happens only on this PC; it passed on rerun. |
| Frontend vitest (offline) | ✅ **209 passed**, 9 skipped (the integration file skips itself when no API is running) |
| Frontend integration tests against a local real-model API | ✅ **9/9 passed**. The first run hit the 5 s default timeout on the first, cold model load ("accepts every sample patient"). It passed in 2.4 s once the models were loaded. |
| Typecheck + production build (`npm run build`) | ✅ Passes |
| Built site: "ESAP Clinical AI" / "ESAP Intelligent" | ✅ 0 left. "Rasdiya" appears 198 times; title "Rasdiya — decision support at hospital intake". |
| Secrets in the pending diff | ✅ None found. `.env` and credential files are not in the change set. |

## 2. AI features (local server, MODEL_MODE=real, experimental on, LLM on, throwaway DB)

| Feature | Result |
|---|---|
| `/assess`, all 5 models | ✅ All `live` and calibrated, in 2.7 s. Results: M-01 top 10, M-02 0.049, M-03 0.325, M-04 0.208, M-05 4.9 d (0.8–24.7). |
| Same case run 3 times | ✅ Identical numbers. One earlier comparison showed a difference I couldn't reproduce. |
| `/predict/*` for each model | ✅ 200, `live` |
| Readmission at discharge | ✅ 200 with discharge fields. 400 without them. |
| `/explain` M-01…M-05 | ✅ 200. M-01 exact-linear with `reconstruction_ok: true`; M-02…M-05 marginal-occlusion with top contributors. |
| Input validation | ✅ 422 for BP 420, age 200, unknown lab, unknown field, and missing demographics |
| `/extract`, `/assess/from-text` | ✅ The stub says it is a stub, and an unconfirmed extraction is blocked |
| Clinician assistant (LLM), EN | ✅ Captured age, sex, ED, BP, HF history and 2 labs in 2.6 s; labs and history are marked "needs confirmation" |
| Clinician assistant, AR | 🟡 It works, but the reply is in English, and sex was not captured from "مريض" (masculine "patient") (B3) |
| Patient red flags, EN (chest pain, can't breathe, stroke signs, "no chest pain") | ✅ All correct, with 997 |
| Patient red flags, AR | 🔴 "ألم في الصدر" works and the negation is handled. **"عندي ألم شديد في الصدر", "لا أستطيع التنفس" and "صدري يؤلمني" give no emergency message.** (B2) |
| Patient calling `/assess` | ✅ 403 |

## 3. Problems found

### B1. `/explain` returns risk scores to roles without `assess:run` (High, also live in production)

- **Steps:** sign in as a patient (Delia Salib), a staff nurse (Lucas Beaulieu) or a pharmacist (Ezra Stein). `POST /api/v1/assess` and `/predict/mortality` both return 403. Then `POST /api/v1/explain?model_id=M-02` with any case.
- **Found:** 200, and the body has `outcome.result.probability` (0.0486). I confirmed this on production as the patient: `/assess` returns 403, `/explain` returns 200 with the probability.
- **Why it matters:**
  - A patient can run the model on any made-up case and see the raw score. This breaks the guarantee `patient_sees_raw_scores: false` and the "no risk score for patients" rule from #19.
  - `/explain` also skips the tenant's model-display policy and plan entitlements, which `_single()` applies.
- **Where:** `backend/app/routers/clinical.py`, `explain()`. It only checks `explain:view`, which patients and nurses have as "scoped", and returns the full `outcome`.

### B2. Arabic red-flag check misses common phrasings (High)

The chest-pain rule fails when an adjective sits between "ألم" and "في الصدر" (شديد / قوي / حاد), and on "صدري يؤلمني". The breathing rule matches "أتنفس" but not "التنفس". Details and a phrase table are in `QA Live Test - 29 Nov 2026.md` (N1). Unit tests pass because they don't include these phrasings.

### B3. Assistant answers Arabic messages in English (Medium)

- Patient (no red flag) and clinician messages sent with `lang: "ar"` get English replies, e.g. "Captured: Age 68; Blood pressure 150/90. Please provide the patient's recorded sex."
- The clinician message "مريض عمره 68" did not capture sex.

### B4. Integration test timeout on cold start (Low, test only)

`src/api/integration.test.ts` "accepts every sample patient…" fails at the 5 s default when it is the first call after the real models load. It needs a longer timeout for that test.

### B5. Model output to review (Low, model quality, not code)

The sample case (74F, dyspnoea, cough, fever) gets "Abdominal hernia (DIG010)" as the top differential at 0.94, driven by sodium and hemoglobin. The "cold-start: no prior history" warning shows even with `n_prior_admissions: 2` and `charlson_index: 4`, because it counts only coded prior diagnoses. The wording could say "no coded prior diagnoses".

## 4. Not covered in this run

- **The screens were not clicked through in a browser.** The 162 frontend smoke tests render every route, but nobody looked at the screens.
- **Tower B note embedder:** it can't run on this PC (Application Control blocks `regex`), so it was covered only by the cached-embedding tests.
- **Polar payments and real email delivery:** not called, to avoid sandbox charges and real emails.

## 5. Before deploying

1. Decide whether B1 and B2 are fixed in this release. Both are already live, so committing the rename doesn't make them worse.
2. After the push, Vercel deploys the frontend. The backend files changed by the rename (`config.py`, `mailer.py`, `main.py`, `notify.py`, `routers/admin.py`, `billing.py`, `chat.py`, `exports.py`, `ops_incidents.py`, `seed/seed.json`, `tests/test_email_flows.py`) need copying to the server and a restart.
3. The server `.env` sets `ESAP_MAIL_FROM="Rasdiya <no-reply@rasdiya.health>"`, so the new default in `config.py` does not change the live sender.
