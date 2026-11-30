/**
 * The admit form's checks on name, MRN and bed (QA G1, 30 Nov 2026).
 * Production held an email address as an MRN and as a patient name, and beds
 * such as "-", "dd" and "4--16"; every staff list shows these fields. The API
 * applies the same rules (backend/app/routers/clinical_ops.py), so keep them in step.
 */
const MRN_RE = /^[A-Za-z0-9](?:[A-Za-z0-9._/-]{0,38}[A-Za-z0-9])?$/;
const BED_RE = /^[A-Za-z0-9]+(?:[ ./-][A-Za-z0-9]+)*$/;

/** Returns what is wrong with one admit field, or null when it is fine (an empty field is left to "required"). */
export function admitFieldError(field: "name" | "mrn" | "bed", raw: string): string | null {
  const v = raw.trim();
  if (!v) return null;
  if (field === "name") {
    const letters = [...v].filter((c) => /\p{L}/u.test(c)).length;
    return v.includes("@") || letters < 2 ? "Enter the patient's name, not an email address or a code." : null;
  }
  if (field === "mrn") {
    return MRN_RE.test(v) ? null : "MRN can use letters, digits and - . / _ only, with no spaces or @.";
  }
  if (v.length > 24) return "Bed can be at most 24 characters.";
  return BED_RE.test(v) ? null : "Bed can use letters, digits, spaces and - . / , starting and ending with a letter or digit.";
}
