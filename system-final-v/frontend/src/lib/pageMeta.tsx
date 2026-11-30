/**
 * A title per page, a canonical link, and noindex for everything behind
 * sign-in (QA issue 12). Every page used to be titled "ESAP Intelligent AI
 * Healthcare", which reads the same in every tab and every search result.
 */
import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { t } from "@/i18n";

const ORIGIN = "https://rasdiya.health";
const SITE = "Rasdiya";

const PUBLIC: Record<string, string> = {
  "/": "Decision support at hospital intake",
  "/product": "Decision support at hospital intake",
  "/evidence": "Model evidence",
  "/security": "Security and compliance",
  "/pricing": "Pricing",
  "/faq": "Questions and answers",
  "/waitlist": "Join the waitlist",
  "/privacy": "Privacy policy",
  "/terms": "Terms of service",
};

/**
 * First match wins, so a screen's own title comes before its area's fallback.
 * Every screen in a console gets its own title (QA G4, 30 Nov 2026): one title
 * per area made the tabs and the browser history impossible to tell apart.
 */
const SECTIONS: [string, string][] = [
  ["/login", "Sign in"], ["/signup", "Create an account"], ["/reset-password", "Reset your password"],
  ["/invite/", "Accept an invitation"], ["/caregiver/", "Carer access"], ["/welcome", "Welcome"],
  // Real pages that used to fall through to "Page not found" (QA G3).
  ["/demo-role", "Sign in as any role"], ["/billing/success", "Payment received"], ["/verify-email", "Verify your email"],
  ["/doctor/worklist", "Worklist"], ["/doctor/encounters/new", "New encounter"], ["/doctor/discharge", "Discharge planning"],
  ["/doctor/encounters/", "Encounter"],
  ["/nurse/roster", "Unit risk roster"], ["/nurse/my-patients", "My patients"], ["/nurse/triage", "Triage"],
  ["/nurse/handoff", "Handoff summary"], ["/nurse/encounters/new", "Admit a patient"], ["/nurse/encounters/", "Encounter"],
  ["/nurse/", "Nursing"],
  ["/models", "Model basis"], ["/help", "Help"],
  ["/admin/home", "Hospital admin"], ["/admin/roster", "Roster"], ["/admin/invites", "Invites"],
  ["/admin/facilities", "Facilities & units"], ["/admin/roles", "Roles & scopes"], ["/admin/integrations", "Integrations"],
  ["/admin/models", "Model & display"], ["/admin/org", "Org settings"], ["/admin/usage", "Usage & outcomes"],
  ["/admin/fairness", "Fairness audit"], ["/admin/interop", "Interop & transfer"], ["/admin/audit", "Audit log"],
  ["/admin/billing", "Billing"], ["/admin/", "Hospital admin"],
  ["/ops/fleet", "Fleet dashboard"], ["/ops/provision", "Provisioning wizard"], ["/ops/incidents", "Incidents"],
  ["/ops/rollout", "Model rollout"], ["/ops/config", "Global config"], ["/ops/plans", "Plan catalog"],
  ["/ops/waitlist", "Waitlist"], ["/ops/users", "All users"], ["/ops/support", "Support tickets"],
  ["/ops/announcements", "Announcements"], ["/ops/break-glass", "Break-glass"], ["/ops/audit", "Platform audit log"],
  ["/ops/tenants/", "Tenant"], ["/ops", "Platform operations"],
  ["/patient/home", "My health"], ["/patient/intake", "Tell us how you feel"], ["/patient/previsit", "Ready to share"],
  ["/patient/results", "My results"], ["/patient/records", "My records"], ["/patient/sharing", "Share & consent"],
  ["/patient/care-team", "Care team"], ["/patient/family", "Family access"], ["/patient/settings", "Settings"],
  ["/patient/", "Patient portal"],
  ["/design", "Design system"], ["/account", "Account and security"], ["/support", "Help and support"],
];

export function titleFor(pathname: string): { title: string; indexable: boolean } {
  if (pathname in PUBLIC) return { title: PUBLIC[pathname], indexable: true };
  const hit = SECTIONS.find(([p]) => pathname === p || pathname.startsWith(p.endsWith("/") ? p : `${p}/`));
  return { title: hit ? hit[1] : "Page not found", indexable: false };
}

function setMeta(selector: string, create: () => HTMLElement, apply: (el: HTMLElement) => void) {
  let el = document.head.querySelector<HTMLElement>(selector);
  if (!el) {
    el = create();
    document.head.appendChild(el);
  }
  apply(el);
}

export function PageMeta() {
  const { pathname } = useLocation();
  useEffect(() => {
    const { title: en, indexable } = titleFor(pathname);
    // Arabic tab titles on the pages that are shown in Arabic (QA L6); t() is
    // English everywhere else, so the consoles keep English titles.
    const title = t(en);
    document.title = `${title} · ${SITE}`;
    const canonical = `${ORIGIN}${pathname === "/product" ? "/" : pathname}`;
    setMeta('link[rel="canonical"]', () => Object.assign(document.createElement("link"), { rel: "canonical" }),
      (el) => el.setAttribute("href", canonical));
    setMeta('meta[property="og:url"]', () => { const m = document.createElement("meta"); m.setAttribute("property", "og:url"); return m; },
      (el) => el.setAttribute("content", canonical));
    setMeta('meta[property="og:title"]', () => { const m = document.createElement("meta"); m.setAttribute("property", "og:title"); return m; },
      (el) => el.setAttribute("content", `${title} · ${SITE}`));
    setMeta('meta[name="robots"]', () => Object.assign(document.createElement("meta"), { name: "robots" }),
      (el) => el.setAttribute("content", indexable ? "index, follow" : "noindex, nofollow"));
  }, [pathname]);
  return null;
}
