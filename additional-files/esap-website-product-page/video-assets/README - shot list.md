# Rasdiya: screenshots for the product video

These are screenshots of the live site, https://rasdiya.health, taken on 29 Nov 2026. All use the **dark theme**.

**Image sizes:**
- Desktop: 3840 × 2160 (4K, 16:9), so you can zoom in and pan without losing sharpness.
- Mobile: 1170 × 2532 (phone portrait).
- Files with `full` in the name are long, full-page images. Use them for slow vertical scrolls.

**Folder layout:** each feature has its own folder, with an `en/` folder (English) and an `ar/` folder (Arabic, right to left). Inside a folder, the files are numbered in the order they would play.

**Why some features have no Arabic:** Arabic is available on the public pages (product page, sign-in, evidence) and the patient side (portal and patient assistant). The clinician, nurse, admin and ops screens are English-only in the product, so those folders have `en/` only.

## AI and UI/UX highlights (suggested hero shots)

| Moment | File |
|---|---|
| Clinician types a plain-language note → the AI assistant fills in the structured fields | `05-ai-clinician-assistant/en/02-assistant-captured-fields.png`, `03-assistant-panel-closeup.png` |
| Five AI estimates on one screen, each with a "Calibrated" badge | `06-ai-assessment-results/en/01-results-top.png` |
| "Why this estimate?": the factors behind a number | `06-ai-assessment-results/en/10-why-this-estimate.png` |
| Asking the AI about this patient's assessment | `07-ai-ask-the-assessment/en/02-ask-answer.png`, `03-ask-follow-up.png` |
| Patient assistant in plain language (EN and AR) | `12-ai-patient-assistant/*/02-assistant-conversation*.png` |
| Safety: the patient assistant spots chest pain and tells them to call 997 (EN and AR) | `12-ai-patient-assistant/*/03-assistant-emergency-safety*.png` |
| Bed grid on the nursing ward | `09-nursing/en/02-bed-grid.png`, `02b-bed-grid-scrolled.png` |
| Phone layout | `*-mobile*.png` in 11, 12 and 16 |

## Folders

| Folder | What it shows | EN | AR |
|---|---|---|---|
| 01-product-page | Product page, hero and each section in turn, plus a full-page image for scrolling | ✅ | ✅ |
| 02-sign-in | Sign-in and the one-click demo role picker | ✅ | ✅ |
| 03-physician-worklist | Physician worklist, in default order and sorted by mortality estimate | ✅ | — |
| 04-new-admission-intake | New admission form, empty and with a sample patient loaded | ✅ | — |
| 05-ai-clinician-assistant | AI intake assistant: note in, structured fields out, then a follow-up message | ✅ | — |
| 06-ai-assessment-results | Results screen, close-ups of each card, and "Why this estimate?" | ✅ | — |
| 07-ai-ask-the-assessment | The "Ask" chat about one assessment | ✅ | — |
| 08-timeline-and-history | Encounter timeline, run history and the intake record | ✅ | — |
| 09-nursing | Charge nurse unit roster, bed grid, triage, shift handoff, staff nurse's patients | ✅ | — |
| 10-discharge-planning | Case manager's discharge board | ✅ | — |
| 11-patient-portal | Patient home, released results, records, care team, sharing and consent, family access, pre-visit, symptom form and its 997 emergency banner. Desktop and mobile. | ✅ | ✅ |
| 12-ai-patient-assistant | Patient AI assistant: opening, a conversation and the emergency reply. Desktop and mobile. | ✅ | ✅ |
| 13-hospital-admin-console | Admin home, usage and outcomes, roster, roles, model settings, integrations, billing, audit log, fairness audit | ✅ | — |
| 14-platform-ops-console | Fleet, incidents, break-glass, model rollout | ✅ | — |
| 15-models-and-evidence | Model cards and the public evidence page | ✅ | ✅ (evidence) |
| 16-ui-ux-design | Design system page, and the worklist, results and product page on a phone | ✅ | ✅ (product page) |

## Notes for the editor

- Every screen shows the "Demo · synthetic data only" badge. All patients are made up.
- The featured patient **Layla Hassan** (74 F, results Calibrated) was admitted for these shots using the built-in sample patient.
- On the worklist, roster, bed grid, triage, handoff, my-patients and discharge screens, leftover test patients (named "test", "Atik", "mub", and similar) were hidden from the frame. Nothing else was changed.
