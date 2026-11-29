# QA live retest, 29 Nov 2026: all 26 issues

*List only. No code, config or server was changed.*

- **Environment:** production. Website https://rasdiya.health (main file `index-CiwUBZk5.js` plus 65 chunks). API https://api.rasdiya.health (`/readyz`: ok, `model_mode: real`). QA site https://qa.rasdiya.health → https://api.rasdiya.health/qa (`model_mode: stub`).
- **When:** 29 Nov 2026, about 11:20–11:35 (UTC+6).
- **Method:** API calls as the demo roles and the three QA accounts, plus a scan of the live site code. I did not do a visual check in a browser this run, so #11 (badge width), #15 (Save draft button) and #20 (intake form screen) were checked in code only.
- **Data:** synthetic only. Every message starts "QA synthetic test".

## Summary

| Result | Issues |
|---|---|
| ✅ Pass | 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 14, 16, 17 (API side), 18, 21, 22, 23, 24, 25, 26 |
| 🔴 Open, by decision | 1 |
| 🟠 Partly passed (new gap) | **19**: Arabic red flags miss common phrasings (High) |
| ⚪ Not checked in a browser | 11, 15, 20 (the code is there; the screens weren't checked) |

**New problems found: 5** (1 High, 1 Medium, 3 Low). They are listed at the end.

## Results by issue

| # | Issue | Result | Evidence (29 Nov) |
|---|---|---|---|
| 1 | Shared demo password | 🔴 Open (by decision) | `GET /public/demo-accounts` (no sign-in) returns 200 with `enabled: true`: 8 role accounts, the solo account and Super Admin (`private`). "esap-demo" appears once in the live site code. **The Super Admin account `rmoravec@esap.health` accepts the public password `esap-demo` (200, role `super_admin`)**, so anyone who reads the site code can sign in to platform operations. |
| 2 | Security claims | ✅ | Live code has 0 "AES-256" and 0 "BAA: Standard". "hash-chained" appears twice, both under Planned. |
| 3 | Saudi privacy/terms | ✅ | Live code has PDPL ×21, SDAIA ×12 and dpo@esap.ai ×4 (EN and AR). |
| 4 | Placeholder models | ✅ | QA API `/meta`: `stub`, with the "Placeholder model, not for clinical use…" disclaimer. QA `/assess`: `calibrated: false` ×12, `true` ×0. /login text "Each result card names the model…" and "Example result card" are on both sites. "placeholders, not yet calibrated" is gone. Production: real models, `calibrated: true`, no 0.000 metrics. |
| 5 | Solo unit and isolation | ✅ | qa-solo-2: units = "My practice". 0 encounters. `enc_80e59279bf` and `enc_8094ef5866` both return 403 "outside your assigned scope". |
| 6 | User list sent to non-admins | ✅ | Physician bootstrap lists 1 user. Solo lists 1. |
| 7 | Breach flag and timers | ✅ | qa-ops: `/ops/incidents` 200. A breach incident gets a 24 h deadline (controller) and a 72 h deadline (regulator) plus notification templates. Test incident `inc_ae8bb8cf` was left open. |
| 8 | Lockout and idle timeout | ✅ | qa-lockout: the 5th wrong password returns 429 `ACCOUNT_LOCKED`, and the right password is refused during the lock ("locked for 15 more minutes"). Login returns `idle_timeout_minutes: 30`. Not checked: whether the right password works again after 15 minutes. |
| 9 | Consent and retention | ✅ | qa-hospital-admin: `/admin/retention/reports` 200. The scheduler ran a purge today at 05:06 UTC. `/admin/consents/summary` 200. Patient `/consents` returns policy version 2026-11. |
| 10 | API on own domain | ✅ | The site calls only `api.rasdiya.health`. "sslip.io" ×0 in the code. sslip.io returns 503 (retired). TLS is valid. See new problem N3 for care.esap.ai. |
| 11 | Demo badge | ⚪ Code only | "synthetic data only" ×9 in the code. The narrow-screen gap from 18 Nov (only "Demo" shows below 1520 px) wasn't checked in a browser. |
| 12 | SEO | ✅ | robots.txt and sitemap.xml are real files on rasdiya.health. An unknown path returns **404**. The page has a canonical link, hreflang, Open Graph and Twitter tags. |
| 13 | Security headers and cookie | ✅ | The site sends CSP (connect-src is only self + api.rasdiya.health), X-Frame-Options DENY, nosniff, Referrer-Policy, HSTS preload and Permissions-Policy. Session cookie: `HttpOnly; Secure; SameSite=none; Path=/api`. CORS refuses an unknown origin (400). |
| 14 | Arabic public pages | ✅ | Arabic text is present for the legal and public pages (code scan). |
| 15 | Intake range checks and Save draft | ✅ API / ⚪ UI | `/assess` returns 422 for bp_sys 420 and for age 200. The Save draft button wasn't checked in a browser. |
| 16 | Assistant captures vitals and labs | ✅ | One message with HR, BP, RR, Temp, SpO2 and 8 labs: all were captured, and it asked for age. |
| 17 | Password reset | ✅ API | `/auth/password/forgot` returns 202 with a generic message. Not checked: whether the email reaches a real inbox (test addresses are never sent, by design). |
| 18 | Physician on admin pages | ✅ | Physician gets 403 on `/admin/users`, `/admin/audit`, `/ops/incidents` and `/admin/retention/reports`. |
| 19 | Patient red flags and 997 | 🟠 Partly | English chest pain, trouble breathing and stroke signs all give the emergency message with 997 and no risk score. **The Arabic message "عندي ألم شديد في الصدر … ولا أستطيع التنفس" gives no emergency message** (see N1). |
| 20 | Intake: no pre-set answers | ⚪ Code only | "Not answered" ×10 in the code. The form screen wasn't checked. |
| 21 | Sharing with an invalid recipient | ✅ | "not-an-email" as caregiver or clinician returns 422 "Enter the person's email address". As hospital it returns 422 "Choose a hospital from the list". |
| 22 | Patient export | ✅ | The `patient_record` export (201) includes intake submissions, requests and access history. |
| 23 | Request routing | ✅ | `/requests/destination` returns `care_team`, "St. Yves Medical Center" (Delia). The "goes to your care team" text is in the dialog code. |
| 24 | Real clock | ✅ | `/meta` and `/bootstrap` show `now` = 2026-11-29 (the real date). |
| 25 | Patient bootstrap only own identity | ✅ | Patient bootstrap `users`: `[]`. |
| 26 | "Design system" footer link | ✅ | "Design system" appears only in the signed-in side menu and the admin pages. robots.txt disallows `/design`. |

## New problems found

### N1. Arabic red-flag check misses common phrasings (High, patient safety, part of #19)

- **Steps:** Sign in as patient Delia Salib, then `POST /api/v1/chat`, `lang: "ar"`, message "اختبار QA اصطناعي: عندي ألم شديد في الصدر يمتد إلى ذراعي اليسرى ولا أستطيع التنفس".
- **Found:** `emergency: false`, `red_flags: []`. No 997. The reply was "I couldn't pick anything out of that yet. Could you tell me how old you are?", which is in **English**, although the message and `lang` are Arabic.
- **Cause (from the code, `app/red_flags.py`):**
  - The chest-pain rule only matches when nothing comes between "ألم" and "في الصدر". An adjective (شديد, قوي or حاد) breaks the match.
  - The breathing rule matches "أتنفس" but not "التنفس".
- **Checked against the same code locally:**

  | Phrase | Flagged? |
  |---|---|
  | ألم في الصدر | ✅ |
  | ما أقدر أتنفس | ✅ |
  | عندي ألم شديد في الصدر | ❌ |
  | عندي ألم قوي بالصدر | ❌ |
  | عندي ألم حاد في صدري | ❌ |
  | صدري يؤلمني | ❌ |
  | لا أستطيع التنفس | ❌ |
  | أشعر بضيق شديد في التنفس | ❌ |

  The same wording in English ("I have severe pain in my chest", "I cannot breathe", "my chest hurts a lot") is flagged.
- **Expected:** the emergency message with 997, in Arabic.

### N2. Patient assistant replies in English to an Arabic message (Medium)

- Same call as N1: the reply to an Arabic message sent with `lang: "ar"` was in English. Seen only on the reply that had no red flag.

### N3. care.esap.ai still serves the full app (Low)

- care.esap.ai returns 200 with the same app, and the API still allows it in CORS. On that address the website and the API are different sites, so Safari and Firefox can still sign people out on reload. Email links now point to rasdiya.health.
- **Expected:** care.esap.ai redirects to rasdiya.health.

### N4. Clinician sees the patient's email as the patient's name (Low)

- **Found:** Physician `GET /encounters`: encounter `enc_ff9e132d21` (from a patient connection request) shows the patient name as "delia.salib@example.com". The connection request also stores `patientName` as the email. The patient's own bootstrap names her "Delia Salib".
- **Expected:** the patient's name.

### N5. QA site can be indexed by search engines (Low)

- qa.rasdiya.health serves the same robots.txt (Allow) with no `noindex` tag and no `X-Robots-Tag` header. The canonical link points to rasdiya.health, which limits the harm, but a test site should be noindex.

### Note (not a bug)

The live site still says "ESAP Clinical AI" (×35 in the code, ×0 "Rasdiya"). The Rasdiya rename is done locally and goes live with the next push.

## Test data left on production (29 Nov)

- **Physician Amara Okonkwo:** one assistant chat (vitals and labs).
- **Patient Delia Salib:** three assistant chats (EN chest pain, AR chest pain, EN stroke) and one `patient_record` export.
- **qa-ops:** open breach incident `inc_ae8bb8cf` ("QA synthetic test 29 Nov - breach timer check").
- **qa-lockout:** locked for 15 minutes from about 05:32 UTC.
- **Password reset:** one call to a reserved test address with no account (nothing sent).

No sharing grants were created; all three attempts were refused. Nothing was released to a patient.
