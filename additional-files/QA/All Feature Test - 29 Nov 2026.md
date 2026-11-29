# All-feature test: rasdiya.health, 29 Nov 2026

*This is a list of problems; nothing was fixed. Production, after the Rasdiya release. It follows on from `Live Feature Test - 29 Nov 2026.md` (page crawl, L1–L10) and does not repeat those items.*

## How it was tested

1. **Role × endpoint sweep (API).** All 15 identities (14 demo roles + signed-out) were run against every route in the live `openapi.json`, about 123 per role.
   - Read routes were called with real IDs.
   - Write routes were called only with made-up IDs, so nothing could change.
2. **Click every control (browser).** Each role signed in and visited every screen in its own menu, plus one encounter's results / intake / timeline / history (or vitals) screens. On each screen the test clicked every button, tab, switch and checkbox; when a dialog opened, it also clicked the dialog's main button.
   - Writes were blocked in the browser. Each write a control *would* have sent was logged and then checked against what the server allows for that role.
   - Coverage: **157 screens, about 1,300 controls.**
3. **Write features for real**, with "QA synthetic test" data:
   - on the isolated solo tenant (clinician features);
   - on demo patient Delia Salib (patient features);
   - on the platform side (break-glass).

## Result: what works ✅

| Area | Result |
|---|---|
| Page health while clicking | ✅ **0** script errors, **0** console errors, **0** failed reads across 157 screens / 1,300 controls |
| Read permissions (API) | ✅ Matches the role matrix: <br>• admin roles get 403 on charts<br>• only Super Admin reaches `/ops/*`<br>• only the patient reaches `/patient/*`<br>• signed-out gets 401 everywhere except public routes |
| Write permissions on items by ID | ✅ The same pattern for all 40 routes (admin, ops, encounter, task and transfer actions) |
| Client header (CSRF) check | ✅ Every write without the `x-esap-client` header is refused (403) |
| Break-glass | ✅ Super Admin has no standing chart access (403 "break-glass only"). Approving your own request is refused: "must be approved by someone other than the requester". The requester can deny their own request. |
| IT Admin → clinical role (Bug 28) | ✅ Inviting a physician: 403 "reserved to the Hospital Admin" |
| Cross-tenant | ✅ The solo account cannot add a task to a St. Yves encounter (404) |
| Clinician features (solo) | ✅ Ask the assessment, vitals (out-of-range BP rejected with 422), acknowledge, tasks (create and done), encounter-summary export, handoff, close (acknowledging after close → 409), clinician assistant |
| Billing checkout | ✅ Creates a Polar **sandbox** checkout URL for the Free → Pro upgrade |
| Patient features | ✅ Symptom form, pre-visit form, submissions list, access log (shows the patient's own submissions), results, records, care team, hospitals list. Sharing rejects a grantee that is not an email address. |
| Patient symptom form, English red flag | ✅ "crushing chest pain, cannot breathe" → `emergency: true`. The "Chest pain" chip shows the 997 banner. |
| Worklist "Open next unreviewed" | ✅ Opens the next unreviewed results screen |

## Problems found

| # | Severity | Problem | Where / evidence |
|---|---|---|---|
| F1 | 🔴 High | **Results can be released to the patient before any clinician has acknowledged them.** Release is accepted when the encounter state is `assessed`, not only after acknowledgement. The role guide says the patient sees "never anything before a clinician has read and signed off on it". | Solo encounter `enc_6f0e687c8d` in state `assessed`: `POST /encounters/{id}/release` → **200** (`rr_e6f60f2fff`). Code: `backend/app/routers/clinical.py:504` allows `{"assessed", "acknowledged", "awaiting_cosign", "closed"}` |
| F2 | 🔴 High | **A staff nurse can release results to the patient.** Release only checks `patient:write`, and the staff nurse has it (scoped). Together with F1, a nurse can send a patient results that no clinician has reviewed. | As `lucas.beaulieu`, release on an unassessed encounter in their scope passes the role and scope checks; it stopped only at 409 "Nothing has been assessed". Charge nurse, pharmacist and auditor get 403. `clinical.py:502` |
| F3 | 🟠 Medium | **The QI auditor (meant to be read-only) can escalate patients to the attending and mark tasks done.** Both only need `patient:read`, which the auditor holds. | `POST /encounters/enc_1000/escalate` as `leila.aziz` passes the role and scope checks (it stopped only at the invalid-urgency 422). `POST /tasks/{id}/done` passes the role check. `clinical_ops.py:303`, `:371` |
| F4 | 🟠 Medium | **Auditor, Privacy Officer and IT Admin can close patient requests.** Each sees the "Handled" button on /admin/home, and the server allows it to anyone with `audit:view` or `tenant:manage`. The retention code says the auditor "may read the reports, not cause what the reports record", but here the auditor can change a patient's connection request. | The click test logged `POST /requests/cr_eb9c5c1c27/status {"status":"closed"}` from all four admin roles. `requests.py:237` |
| F5 | 🟠 Medium | **Charge nurse "Export" on the handoff screen gets a 403** (a button the role isn't allowed to use). The charge nurse has no `export:phi`. | /nurse/handoff → Export → `POST /exports {"kind":"handoff"}` → **403** "needs one of: export:phi" |
| F6 | 🟠 Medium | **The patient symptom form misses the Arabic emergency phrasing too** (not only the assistant, L1). | `POST /patient/intake` with "عندي ألم شديد في الصدر ولا أستطيع التنفس" → `emergency: false`. The same sentence in English → `true`. |
| F7 | 🟠 Medium | **Auditor and pharmacist ("scoped" read) get every St. Yves encounter with full PHI.** That is all 44 encounters, with name, MRN, risks and the assessment input features. The staff nurse, also "scoped", gets 16. The guide says the auditor has no clinical workspace. Please confirm whether the auditor should see named charts, and what "scoped" means for these two roles. | `GET /encounters`, `/encounters/enc_1000`, `/encounters/enc_1000/assessments` as `leila.aziz` and `ezra.stein` → 200 |
| F8 | 🟡 Low | **Vitals are accepted on a closed encounter** (201), and are still marked `atT0: true`. | Solo `enc_6f0e687c8d` after close → `obs_b997c0e12e` |
| F9 | 🟡 Low | **Acknowledge can be repeated.** A second acknowledge returns 200 again instead of saying it is already acknowledged. | Solo encounter, two calls |
| F10 | 🟡 Low | **Role-mapping settings crash (500) on a wrong-format value** instead of returning 422. | `PUT /settings/roles {"patch":{"titleMap":{"X":"physician"}}}` as IT Admin → 500. `settings.py:98` calls `mapping.get()` on a string |
| F11 | 🟡 Low | **Settings accept and store unknown keys.** Setting a key to null keeps it in the stored settings (as `null`). | `PUT /settings/roles {"patch":{"job_title_map":…}}` → 200 and stored |
| F12 | 🟡 Low | **An unknown checkout ID gives 502** "The payment provider refused the request" instead of 404. | `GET /billing/checkout/co_qa_bogus`, every role |
| F13 | 🟡 Low | **The failed-save message is out of date and misleading in production.** It says "Not saved — the API is not reachable, so this demo is running on the bundled dataset." There is no bundled dataset any more (per `bootstrap.ts:78`). A clinician whose connection drops is told they are in a demo. | `frontend/src/api/actions.ts:19` |
| F14 | ⚪ Info | `https://api.rasdiya.health/openapi.json` and `/docs` are public and list all 151 routes. | |
| F15 | ⚪ Info | St. Yves encounter `enc_ff9e132d21` has patient name **"delia.salib@example.com"** (an email address used as the name, 22 M). This is left over from an earlier connection test, and staff can see it on their lists. | |
| F16 | ⚪ Info | The assessment chat writes "The **icu** admission estimate…" (lower case). | `POST /encounters/{id}/ask` |
| F17 | ⚪ Info | The patient can read `/settings/plan_catalog`, including the pilot price override "$18,500". Clinicians get 403. | |

## Test data left on production

- **Solo tenant (QA Solo Tester 2), `enc_6f0e687c8d`:**
  - release `rr_e6f60f2fff`
  - 2 vitals readings
  - acknowledged twice
  - task `task_ad768fc585` (done)
  - export `exp_3cf2cd97717f`
  - handoff `ho_16bda9fbba`
  - the encounter is now **closed**
  - 2 assessment-chat questions and 1 clinician-assistant chat
  - 1 Polar sandbox checkout (unpaid)
- **Delia Salib:** 4 symptom forms (3 EN, 1 AR) and 1 pre-visit form, all "QA synthetic test". They are shared with the St. Yves care team.
- **Break-glass:** `bg_590b60a333` on the solo tenant, denied.
- **St. Yves settings (written as IT Admin `kofi.mensah`):**
  - `roles` now contains `job_title_map: null`
  - `org` contains `qa_unknown_key_test: null`
  - Neither has any effect. They can't be removed through the API (see F11).
- **Audit log:** entries for all of the above.
- The click test blocked every write, so it changed nothing.
