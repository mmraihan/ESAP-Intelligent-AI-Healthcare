/**
 * Self-serve sign-up switch. Sign-up is on hold (manager, 26 Nov 2026): every
 * "Try it free" / "Create an account" entry point goes to the waitlist and
 * /signup redirects there. Set VITE_SIGNUP_OPEN=1 at build time to reopen it
 * (and ESAP_SIGNUP_OPEN=1 on the API, which refuses sign-ups while closed).
 * Invitations (/invite) are not affected.
 */
const raw = ((import.meta as ImportMeta & { env?: Record<string, string> }).env?.VITE_SIGNUP_OPEN ?? "")
  .trim()
  .toLowerCase();

export const SIGNUP_OPEN = ["1", "true", "yes", "on"].includes(raw);

/** Where a "get started" button goes: the sign-up form when open, else the waitlist. */
export const SIGNUP_PATH = SIGNUP_OPEN ? "/signup" : "/waitlist";
