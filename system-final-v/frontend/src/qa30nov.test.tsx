/** Regressions for the 30 Nov 2026 live feature test (G1–G6, L6). */
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { I18nProvider, tServer, useLangStore } from "./i18n";
import { AR } from "./i18n/ar";
import { PageMeta, titleFor } from "./lib/pageMeta";
import { admitFieldError } from "./lib/patientIds";

afterEach(() => {
  cleanup();
  useLangStore.getState().setLang("en");
});

function renderAt(path: string, lang: "en" | "ar" = "en") {
  useLangStore.getState().setLang(lang);
  render(<MemoryRouter initialEntries={[path]}><I18nProvider><PageMeta /></I18nProvider></MemoryRouter>);
  return document.title;
}

describe("G3: real pages are not titled 'Page not found'", () => {
  it.each(["/demo-role", "/billing/success", "/verify-email"])("%s", (p) => {
    expect(titleFor(p).title).not.toBe("Page not found");
  });
  it("an unknown path still is", () => expect(titleFor("/no-such-page").title).toBe("Page not found"));
});

describe("G4: every console screen has its own title", () => {
  const screens = [
    "/admin/home", "/admin/roster", "/admin/invites", "/admin/facilities", "/admin/roles", "/admin/integrations",
    "/admin/models", "/admin/org", "/admin/usage", "/admin/fairness", "/admin/interop", "/admin/audit", "/admin/billing",
    "/ops/fleet", "/ops/provision", "/ops/incidents", "/ops/rollout", "/ops/config", "/ops/plans", "/ops/waitlist",
    "/ops/users", "/ops/support", "/ops/announcements", "/ops/break-glass", "/ops/audit",
    "/patient/home", "/patient/intake", "/patient/previsit", "/patient/results", "/patient/records",
    "/patient/sharing", "/patient/care-team", "/patient/family", "/patient/settings",
    "/nurse/roster", "/nurse/my-patients", "/nurse/triage", "/nurse/handoff", "/nurse/encounters/new",
  ];
  it("no two screens share a title", () => {
    const titles = screens.map((s) => titleFor(s).title);
    expect(new Set(titles).size).toBe(screens.length);
  });
  it("a prefix does not swallow a longer path", () => {
    expect(titleFor("/ops").title).toBe("Platform operations");
    expect(titleFor("/nurse/encounters/enc_1/vitals").title).toBe("Encounter");
  });
});

describe("L6: tab titles follow the language on localised pages", () => {
  it("Arabic on the pricing page", () => expect(renderAt("/pricing", "ar")).toBe(`${AR["Pricing"]} · Rasdiya`));
  it("Arabic on a patient screen", () => expect(renderAt("/patient/results", "ar")).toBe(`${AR["My results"]} · Rasdiya`));
  it("English on a clinical console even with Arabic stored", () => expect(renderAt("/doctor/worklist", "ar")).toBe("Worklist · Rasdiya"));
  it("every public and patient title has an Arabic entry", () => {
    for (const p of ["/", "/evidence", "/security", "/pricing", "/faq", "/waitlist", "/privacy", "/terms", "/login",
      "/signup", "/reset-password", "/invite/x", "/caregiver/accept/x", "/welcome", "/verify-email", "/patient/home"]) {
      expect(AR[titleFor(p).title], p).toBeTruthy();
    }
  });
});

describe("G2: API messages are translated on Arabic pages", () => {
  it("translates a known message", () => {
    renderAt("/login", "ar");
    expect(tServer("Email or password is incorrect.")).toBe(AR["Email or password is incorrect."]);
  });
  it("keeps the number in the lockout message", () => {
    renderAt("/login", "ar");
    const out = tServer("Too many wrong attempts. Sign-in for this address is locked for 12 more minutes. You can reset your password instead.");
    expect(out).toContain("12");
    expect(out).not.toMatch(/[A-Za-z]{4,}/);
  });
  it("leaves an unknown message and English pages alone", () => {
    renderAt("/login", "ar");
    expect(tServer("Something new from the server.")).toBe("Something new from the server.");
    renderAt("/login", "en");
    expect(tServer("Email or password is incorrect.")).toBe("Email or password is incorrect.");
  });
});

describe("G1: admit-form identifiers", () => {
  it.each([
    ["mrn", "atik@example.com"], ["mrn", "MRN 1"], ["mrn", "-"],
    ["name", "delia.salib@example.com"], ["name", "x"], ["bed", "-"], ["bed", "4--16"], ["bed", "�"],
  ] as const)("rejects %s %s", (f, v) => expect(admitFieldError(f, v)).not.toBeNull());
  it.each([
    ["mrn", "MRN-401370"], ["mrn", "SW/2026/0042"], ["name", "Amara Okonkwo"], ["name", "سارة العتيبي"],
    ["bed", "4-12"], ["bed", "ICU 3B"], ["bed", ""],
  ] as const)("accepts %s %s", (f, v) => expect(admitFieldError(f, v)).toBeNull());
});
