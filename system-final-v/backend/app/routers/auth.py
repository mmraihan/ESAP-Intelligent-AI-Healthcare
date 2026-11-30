"""Sign-in, sign-up, invite acceptance, session and break-glass elevation (§10, §4.8)."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from datetime import timedelta

from .. import audit, db, mailer, notify, npi, rbac, session_cookie, settings_store, sso
from ..deps import Actor, current_actor, display_name, end_sessions
from ..errors import ApiError
from ..security import (
    expiry, hash_password, iso, new_token, utcnow, verify_or_burn,
)
from ..config import settings

router = APIRouter(tags=["auth"])

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(Strict):
    email: str
    password: str


class SignupRequest(Strict):
    name: str = Field(min_length=1, max_length=120)
    email: str
    password: str = Field(min_length=8, max_length=200)
    role: str = "physician"
    #: Recorded for a later audit; not verified automatically.
    licence_number: str | None = Field(None, max_length=60)
    #: Website language at sign-up; account emails are written in it.
    lang: str | None = Field(None, pattern="^(en|ar)$")


class AcceptInviteRequest(Strict):
    token: str
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=200)


class PasswordChangeRequest(Strict):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class ElevateRequest(Strict):
    reason: str = Field(min_length=10, max_length=500)
    ticket: str = Field(min_length=2, max_length=64)
    ttl_minutes: int = Field(30, ge=5, le=240)
    #: An approved `/ops/break-glass` grant to start this elevation under. The
    #: elevation then inherits the grant's patient, ticket and expiry.
    grant_id: str | None = Field(None, max_length=40)


class ForgotPasswordRequest(Strict):
    email: str = Field(min_length=3, max_length=200)
    lang: str | None = Field(None, pattern="^(en|ar)$")


class ResetPasswordRequest(Strict):
    token: str = Field(min_length=16, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


# --- lockout (QA issue 8) ----------------------------------------------------
# Counted per email address whether or not it has an account, and the lockout
# message is the same either way, so it does not reveal who is registered.

def _throttle_check(email: str) -> None:
    row = db.connect().execute("SELECT locked_until FROM login_throttle WHERE email=?", (email,)).fetchone()
    if row and row["locked_until"]:
        until = datetime.fromisoformat(row["locked_until"].replace("Z", "+00:00"))
        if until > utcnow():
            minutes = max(1, int((until - utcnow()).total_seconds() // 60) + 1)
            plural = "s" if minutes != 1 else ""
            raise ApiError(429, f"Too many wrong attempts. Sign-in for this address is locked for "
                                f"{minutes} more minute{plural}. You can reset your password instead.",
                           code="ACCOUNT_LOCKED")


def _throttle_fail(email: str) -> bool:
    """Count a failure. True when the address is now locked.

    The count is incremented in SQL, so parallel wrong guesses are all counted
    rather than overwriting each other. Failures older than the lockout window,
    or from before an expired lock, start a fresh count, so occasional typos
    spread over days never add up to a lockout.
    """
    cfg = settings()
    conn = db.connect()
    now = utcnow()
    window = timedelta(minutes=cfg.lockout_minutes)

    def _ts(value: str | None) -> datetime | None:
        return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None

    row = conn.execute("SELECT failures, first_at, locked_until FROM login_throttle WHERE email=?",
                       (email,)).fetchone()
    if row:
        lock_end, first = _ts(row["locked_until"]), _ts(row["first_at"])
        if (lock_end and lock_end <= now) or (not lock_end and (first is None or now - first > window)):
            # Stale: start over. Conditional on first_at, so if a parallel
            # request already restarted the count this does nothing.
            conn.execute(
                "UPDATE login_throttle SET failures=0, first_at=?, locked_until=NULL"
                " WHERE email=? AND COALESCE(first_at, '')=?",
                (iso(now), email, row["first_at"] or ""),
            )
    conn.execute(
        "INSERT INTO login_throttle (email, failures, first_at, locked_until) VALUES (?,1,?,NULL)"
        " ON CONFLICT(email) DO UPDATE SET failures=login_throttle.failures + 1",
        (email, iso(now)),
    )
    failures = conn.execute("SELECT failures FROM login_throttle WHERE email=?", (email,)).fetchone()["failures"]
    locked = failures >= cfg.lockout_threshold
    if locked:
        conn.execute("UPDATE login_throttle SET locked_until=? WHERE email=? AND locked_until IS NULL",
                     (iso(now + timedelta(minutes=cfg.lockout_minutes)), email))
    conn.commit()
    return locked


def _throttle_clear(email: str) -> None:
    conn = db.connect()
    conn.execute("DELETE FROM login_throttle WHERE email=?", (email,))
    conn.commit()


def _identity(role: str) -> dict:
    return (db.document("demo_identity") or {}).get(role, {})


def _session_payload(actor_row: dict, token: str, expires: str) -> dict:
    role = actor_row["role"]
    meta = rbac.roles().get(role, {})
    ident = _identity(role)
    return {
        "token": token,
        "expires_at": expires,
        "idle_timeout_minutes": settings().idle_timeout_minutes,
        "user": {
            "id": actor_row["user_id"],
            "email": actor_row["email"],
            "name": actor_row.get("name") or ident.get("name") or actor_row["email"],
            "title": actor_row.get("title") or ident.get("title") or meta.get("label", role),
            "role": role,
            "tenantId": actor_row["tenant_id"],
            "surface": meta.get("surface", "clinician"),
            "home": meta.get("home", "/"),
        },
        "permissions": rbac.matrix().get(role, {}),
        # The tenant rules a screen needs to label its controls truthfully.
        "policy": {
            "requireResidentCosign": bool(
                settings_store.read("org", actor_row["tenant_id"])["settings"].get("requireResidentCosign", True)),
        },
    }


def _mint(user_id: str, email: str, role: str, tenant_id: str, name: str | None = None) -> dict:
    token = new_token()
    ttl_h = settings().session_ttl_hours
    exp = expiry(ttl_h)
    conn = db.connect()
    conn.execute(
        "INSERT INTO sessions (token, user_id, role, tenant_id, issued_at, expires_at, elevation,"
        " last_seen) VALUES (?,?,?,?,?,?,NULL,?)",
        (token, user_id, role, tenant_id, iso(utcnow()), iso(exp), iso(utcnow())),
    )
    conn.commit()
    session_cookie.remember(token, int(ttl_h * 3600))
    _throttle_clear(email.strip().lower())
    return _session_payload(
        {"user_id": user_id, "email": email, "role": role, "tenant_id": tenant_id, "name": name},
        token, iso(exp),
    )


@router.post("/auth/login")
def login(body: LoginRequest, request: Request):
    email = body.email.strip().lower()
    _throttle_check(email)
    row = db.connect().execute(
        "SELECT user_id, email, password_hash, role, tenant_id FROM credentials WHERE email = ?",
        (email,),
    ).fetchone()

    # Same message and same work either way: a "no such account" that is
    # distinguishable from "wrong password" enumerates staff email addresses.
    if not verify_or_burn(body.password, row["password_hash"] if row else None):
        audit.record(
            Actor("anonymous", body.email, "guest", "t_yves", ""),
            "login.failed", body.email, outcome="error",
            ip=request.client.host if request.client else "unknown",
        )
        if _throttle_fail(email):
            audit.record(Actor("anonymous", body.email, "guest", "t_yves", ""),
                         "login.locked", body.email, outcome="denied",
                         ip=request.client.host if request.client else "unknown")
            _throttle_check(email)
        raise ApiError(401, "Email or password is incorrect.")

    # Checked only after the password, so a suspension is not disclosed to
    # someone who does not know the password.
    user = db.connect().execute("SELECT name, status FROM users WHERE email=?", (row["email"],)).fetchone()
    tenant = db.connect().execute("SELECT status FROM tenants WHERE id=?", (row["tenant_id"],)).fetchone()
    if (user and user["status"] == "suspended") or (tenant and tenant["status"] == "suspended"):
        audit.record(
            Actor(row["user_id"], row["email"], row["role"], row["tenant_id"], ""),
            "login.failed", row["email"], outcome="denied",
            ip=request.client.host if request.client else "unknown",
        )
        raise ApiError(403, "This account is suspended. Contact your administrator.")

    payload = _mint(row["user_id"], row["email"], row["role"], row["tenant_id"],
                    user["name"] if user else None)
    audit.record(
        Actor(row["user_id"], row["email"], row["role"], row["tenant_id"], payload["token"]),
        "login.success", row["email"],
        ip=request.client.host if request.client else "unknown",
    )
    return payload


class SsoCallbackRequest(Strict):
    assertion: str = Field(min_length=8, max_length=8000)


class SsoDevLoginRequest(Strict):
    email: str = Field(min_length=3, max_length=200)
    name: str | None = Field(None, max_length=120)


def _complete_sso(email: str, name: str, tenant_id: str, sso_cfg: dict, request: Request) -> dict:
    """Shared tail of every SSO sign-in: resolve/provision, refuse suspended
    accounts, then mint a session — the same session any other login yields."""
    row = sso.resolve_or_provision(email, name, tenant_id, sso_cfg)
    user = db.connect().execute("SELECT name, status FROM users WHERE email=?", (row["email"],)).fetchone()
    tenant = db.connect().execute("SELECT status FROM tenants WHERE id=?", (row["tenant_id"],)).fetchone()
    if (user and user["status"] == "suspended") or (tenant and tenant["status"] == "suspended"):
        raise ApiError(403, "This account is suspended. Contact your administrator.")
    payload = _mint(row["user_id"], row["email"], row["role"], row["tenant_id"],
                    user["name"] if user else name)
    audit.record(
        Actor(row["user_id"], row["email"], row["role"], row["tenant_id"], payload["token"]),
        "login.success", row["email"], reason="sso",
        ip=request.client.host if request.client else "unknown",
    )
    return payload


@router.get("/auth/sso/discover")
def sso_discover(email: str):
    """Public: does this email's domain sign in through a hospital IdP? Drives the
    login page's decision to show 'Continue with SSO' for a real tenant."""
    return sso.available_for(email)


@router.post("/auth/sso/callback")
def sso_callback(body: SsoCallbackRequest, request: Request):
    """Complete an SSO sign-in from a verified IdP assertion (id_token)."""
    claims = sso.verify_assertion(body.assertion)
    if not claims:
        raise ApiError(401, "That single sign-on response could not be verified.")
    found = sso.config_for_domain(claims["email"])
    if not found:
        raise ApiError(403, "Single sign-on is not configured for this email domain.")
    tenant_id, sso_cfg = found
    return _complete_sso(claims["email"], claims.get("name") or "", tenant_id, sso_cfg, request)


@router.post("/auth/sso/dev-login")
def sso_dev_login(body: SsoDevLoginRequest, request: Request):
    """Dev/demo only (ESAP_SSO_DEV=true): simulate a completed IdP round-trip for
    an email whose domain is SSO-enabled, so the flow is exercisable without a
    live IdP. Disabled in any real deployment."""
    if not sso.dev_enabled():
        raise ApiError(404, "Not found.")
    found = sso.config_for_domain(body.email)
    if not found:
        raise ApiError(403, "Single sign-on is not configured for this email domain.")
    tenant_id, sso_cfg = found
    assertion = sso.mint_dev_assertion(body.email, body.name or body.email, tenant_id)
    claims = sso.verify_assertion(assertion)
    return _complete_sso(claims["email"], claims.get("name") or "", tenant_id, sso_cfg, request)


@router.post("/auth/signup", status_code=201)
def signup(body: SignupRequest, background: BackgroundTasks):
    """Self-serve individual seat (§17) — never a hospital tenant.

    A self-serve account lands in the individual tenant on a clinical role. A
    signup form cannot mint an admin or platform role; those arrive by invite.
    """
    if not settings().signup_open:
        raise ApiError(403, "Sign-up is paused for now. Please join the waitlist at rasdiya.health/waitlist.")
    email = body.email.strip().lower()
    if db.connect().execute("SELECT 1 FROM credentials WHERE email=?", (email,)).fetchone():
        raise ApiError(409, "An account with that email already exists.")

    allowed = {"physician", "resident", "np_pa", "charge_nurse", "staff_nurse",
               "case_manager", "pharmacist", "patient"}
    if body.role not in allowed:
        raise ApiError(403, f"'{body.role}' cannot be self-assigned; it is granted by invitation.")

    # NPI verification (§10.7): a clinician self-serve account that supplies a
    # 10-digit NPI must pass the CMS check-digit test (and the NPPES registry when
    # online verification is enabled). A non-NPI licence string passes through as
    # an unverified registration number rather than being rejected.
    licence = (body.licence_number or "").strip()
    npi_result = None
    if body.role != "patient" and npi.is_npi_shaped(licence):
        npi_result = npi.verify(licence)
        if not npi_result["checksumValid"]:
            raise ApiError(422, "That NPI is not valid — check the 10-digit number and try again.")

    user_id = f"self_{uuid.uuid4().hex[:12]}"
    conn = db.connect()
    conn.execute(
        "INSERT INTO credentials (user_id, email, password_hash, role, tenant_id) VALUES (?,?,?,?,?)",
        (user_id, email, hash_password(body.password), body.role, "t_solo"),
    )
    doc = {
        "id": user_id, "tenantId": "t_solo", "name": body.name, "email": email,
        "roles": [body.role], "scope": "Individual / self-serve", "unitIds": [],
        # Every self-serve account starts on Free; Pro arrives via Polar checkout.
        "plan": "free",
        "status": "active", "mfa": "none", "sso": False,
        "lastActive": iso(utcnow()), "createdAt": iso(utcnow()),
        "localTitle": rbac.roles().get(body.role, {}).get("label", body.role),
        "licenceNumber": licence or None,
        "npi": (npi_result or {}).get("npi"),
        "npiChecksumValid": (npi_result or {}).get("checksumValid"),
        "npiVerified": bool((npi_result or {}).get("verified")),
        "attestedAt": iso(utcnow()) if body.role != "patient" else None,
        "lang": notify.lang_of(body.lang),
        "emailVerified": False,
    }
    db.insert_doc("users", doc, {"tenant_id": "t_solo", "email": email,
                                 "name": body.name, "role": body.role, "status": "active"})
    conn.commit()
    # After the reply goes out, so a slow mail server does not hold up sign-up.
    verify_link = issue_verify_link(user_id, email)
    background.add_task(notify.signup_confirmation, email, body.name, doc["localTitle"],
                        body.role == "patient", verify_link, doc["lang"])
    return _mint(user_id, email, body.role, "t_solo", body.name)


class CaregiverAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=200)


@router.get("/auth/caregiver-invite/{token}")
def caregiver_invite(token: str):
    """What a carer sees before accepting: who invited them and how much access."""
    inv = db.document(f"caregiver_invite:{token}")
    if not inv or inv.get("status") != "pending":
        raise ApiError(404, "That caregiver invitation is not recognised or has been used.")
    return {"patientName": inv["patientName"], "relationship": inv["relationship"],
            "level": inv["level"], "email": inv["email"]}


@router.post("/auth/caregiver-accept", status_code=201)
def caregiver_accept(body: CaregiverAcceptRequest):
    """A carer sets up their own sign-in from a patient's family-access invite.

    Creates (or reuses) the carer's account and links it to the patient. Access
    lives in `caregiver_links` and is read back by `/patient/for-caregiver`; the
    carer never sees a raw score, the same §13.6 gate as the patient.
    """
    inv = db.document(f"caregiver_invite:{body.token}")
    if not inv or inv.get("status") != "pending":
        raise ApiError(404, "That caregiver invitation is not recognised or has been used.")
    email = inv["email"]
    tenant_id = inv.get("tenantId") or "t_solo"

    row = db.one_doc("SELECT doc FROM users WHERE email=?", (email,))
    if row is None:
        user_id = f"cg_{uuid.uuid4().hex[:12]}"
        conn = db.connect()
        conn.execute(
            "INSERT INTO credentials (user_id, email, password_hash, role, tenant_id) VALUES (?,?,?,?,?)",
            (user_id, email, hash_password(body.password), "patient", tenant_id),
        )
        doc = {
            "id": user_id, "tenantId": tenant_id, "name": body.name, "email": email,
            "roles": ["patient"], "scope": "Caregiver", "unitIds": [], "status": "active",
            "mfa": "none", "sso": False, "isCaregiver": True,
            "lastActive": iso(utcnow()), "createdAt": iso(utcnow()), "localTitle": "Caregiver",
        }
        db.insert_doc("users", doc, {"tenant_id": tenant_id, "email": email,
                                     "name": body.name, "role": "patient", "status": "active"})
        conn.commit()
    else:
        user_id = row["id"]

    links = db.document("caregiver_links") or {}
    entries = links.get(email, [])
    if not any(e.get("patientId") == inv["patientId"] for e in entries):
        entries.append({
            "patientId": inv["patientId"], "patientName": inv["patientName"],
            "relationship": inv["relationship"], "level": inv["level"],
            "consentId": inv.get("consentId"), "status": "active",
        })
    links[email] = entries
    db.put_document("caregiver_links", links)
    db.put_document(f"caregiver_invite:{body.token}", {**inv, "status": "accepted"})
    return _mint(user_id, email, "patient", tenant_id, body.name)


def _invite_by_token(token: str) -> dict:
    """Resolve an invite link — by its secret token only, never by invite id.

    Invite ids are short and sequential (`i1`) and appear in the admin console,
    so accepting one by id would let anyone claim a pending seat in a hospital.
    A pending invite past its expiry is marked expired here, on first sight,
    so every screen agrees it can no longer be used.
    """
    invite = db.one_doc("SELECT doc FROM invites WHERE token=?", (token,))
    if invite is None:
        raise ApiError(404, "That invitation link is not recognised.")
    expires = invite.get("expiresAt")
    lapsed = bool(expires) and datetime.fromisoformat(expires.replace("Z", "+00:00")) <= utcnow()
    if invite["status"] == "pending" and lapsed:
        invite = db.patch_doc("invites", invite["id"], {"status": "expired"}, {"status": "expired"})
    return invite


@router.get("/auth/invite/{token}")
def inspect_invite(token: str):
    """Public: what the invite acceptance screen shows before anyone signs up."""
    invite = _invite_by_token(token)
    tenant = db.one_doc("SELECT doc FROM tenants WHERE id=?", (invite["tenantId"],))
    valid = invite["status"] == "pending"
    return {
        "invite": invite,
        "tenant": tenant,
        "valid": valid,
        "reason": None if valid else f"This invitation is {invite['status']}.",
        "role": rbac.roles().get(invite["role"], {}),
    }


@router.post("/auth/invite/accept")
def accept_invite(body: AcceptInviteRequest):
    invite = _invite_by_token(body.token)
    if invite["status"] != "pending":
        raise ApiError(409, f"This invitation is {invite['status']} and can no longer be accepted.")

    email = invite["email"].strip().lower()
    if db.connect().execute("SELECT 1 FROM credentials WHERE email=?", (email,)).fetchone():
        raise ApiError(409, "An account with that email already exists. Sign in instead.")

    user_id = f"inv_{uuid.uuid4().hex[:12]}"
    conn = db.connect()
    conn.execute(
        "INSERT INTO credentials (user_id, email, password_hash, role, tenant_id) VALUES (?,?,?,?,?)",
        (user_id, email, hash_password(body.password), invite["role"], invite["tenantId"]),
    )
    doc = {
        "id": user_id, "tenantId": invite["tenantId"], "name": body.name, "email": email,
        "roles": [invite["role"]], "scope": invite["scope"],
        "unitIds": invite.get("unitIds") or [], "status": "active",
        "mfa": "totp", "sso": True, "lastActive": iso(utcnow()), "createdAt": iso(utcnow()),
        "localTitle": invite.get("localTitle") or rbac.roles().get(invite["role"], {}).get("label", invite["role"]),
    }
    db.insert_doc("users", doc, {"tenant_id": invite["tenantId"], "email": email,
                                 "name": body.name, "role": invite["role"], "status": "active"})
    db.patch_doc("invites", invite["id"], {"status": "active"}, {"status": "active"})
    conn.commit()
    return _mint(user_id, email, invite["role"], invite["tenantId"], body.name)


@router.get("/auth/session")
def session(actor: Actor = Depends(current_actor)):
    user = db.connect().execute("SELECT name FROM users WHERE email=?", (actor.email,)).fetchone()
    row = db.connect().execute("SELECT expires_at FROM sessions WHERE token=?",
                               (actor.token,)).fetchone()
    payload = _session_payload(
        {"user_id": actor.user_id, "email": actor.email, "role": actor.role,
         "tenant_id": actor.tenant_id, "name": user["name"] if user else None},
        actor.token, row["expires_at"],
    )
    payload["elevation"] = actor.elevation
    if actor.via_cookie:
        # The cookie is HttpOnly so page scripts cannot read the session; do
        # not hand the same secret back in a response body (QA issue 13).
        payload["token"] = None
    return payload


@router.get("/auth/whoami")
def whoami(request: Request):
    """The boot check: the current session if there is one, else
    ``{"authenticated": false}`` with a 200, so a signed-out visitor's first
    page load does not log a failed request."""
    try:
        actor = current_actor(request)
    except ApiError as exc:
        if exc.status == 401:
            return {"authenticated": False}
        raise
    return {"authenticated": True, **session(actor)}


@router.post("/auth/password")
def change_password(body: PasswordChangeRequest, request: Request, actor: Actor = Depends(current_actor)):
    """Change your own password. Every other session of yours is signed out."""
    row = db.connect().execute("SELECT password_hash FROM credentials WHERE user_id=?",
                               (actor.user_id,)).fetchone()
    if not verify_or_burn(body.current_password, row["password_hash"] if row else None):
        raise ApiError(403, "Your current password is not correct.")
    if body.new_password == body.current_password:
        raise ApiError(422, "Choose a password you have not used here before.")
    conn = db.connect()
    conn.execute("UPDATE credentials SET password_hash=? WHERE user_id=?",
                 (hash_password(body.new_password), actor.user_id))
    conn.execute("DELETE FROM sessions WHERE user_id=? AND token != ?", (actor.user_id, actor.token))
    conn.commit()
    audit.record(actor, "user.password_change", actor.email,
                 ip=request.client.host if request.client else "unknown")
    return {"changed": True, "other_sessions_ended": True}


_RESET_TTL_MINUTES = 60

FORGOT_MESSAGE = ("If that address has an account, we have emailed it a link to choose a new password. "
                  "The link works for 60 minutes. Hospital staff accounts are reset by the hospital's "
                  "administrator, who has been told.")


def _self_service_reset(role: str, tenant_id: str) -> bool:
    """Patients and self-serve clinicians have no administrator (QA issue 17)."""
    return role == "patient" or tenant_id == "t_solo"


def _user_lang(user_id: str) -> str:
    return notify.lang_of((db.one_doc("SELECT doc FROM users WHERE id=?", (user_id,)) or {}).get("lang"))


def issue_reset_link(user_id: str, email: str, lang: str | None = None) -> str:
    """Create a one-time reset token and email the link. Returns the link.

    In `lang` when the request said which language the page was in, otherwise
    the language saved on the account."""
    raw = new_token()
    now = utcnow()
    conn = db.connect()
    conn.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL",
                 (iso(now), user_id))
    conn.execute(
        "INSERT INTO password_resets (token_hash, user_id, email, created_at, expires_at) VALUES (?,?,?,?,?)",
        (hashlib.sha256(raw.encode()).hexdigest(), user_id, email, iso(now),
         iso(now + timedelta(minutes=_RESET_TTL_MINUTES))),
    )
    conn.commit()
    link = f"{settings().public_url}/reset-password?token={raw}"
    notify.password_reset(email, link, _RESET_TTL_MINUTES, notify.lang_of(lang) if lang else _user_lang(user_id))
    return link


# --- email confirmation ----------------------------------------------------------
# The link is the proof, so only its hash is stored, like a reset token. An
# unconfirmed address can still sign in: confirmation marks the account, and
# the account page asks for it, rather than locking anyone out.


def _verify_key(raw: str) -> str:
    return f"email_verify:{hashlib.sha256(raw.encode()).hexdigest()}"


def issue_verify_link(user_id: str, email: str) -> str:
    raw = new_token()
    now = utcnow()
    db.put_document(_verify_key(raw), {
        "userId": user_id, "email": email, "createdAt": iso(now),
        "expiresAt": iso(now + timedelta(hours=notify.VERIFY_TTL_HOURS)), "usedAt": None,
    })
    user = db.one_doc("SELECT doc FROM users WHERE id=?", (user_id,)) or {}
    db.patch_doc("users", user_id, {"emailVerifySentAt": iso(now)})
    if user.get("emailVerified") is None:
        db.patch_doc("users", user_id, {"emailVerified": False})
    return f"{settings().public_url}/verify-email?token={raw}"


class VerifyEmailRequest(Strict):
    token: str = Field(min_length=16, max_length=200)


@router.post("/auth/email/verify")
def verify_email(body: VerifyEmailRequest):
    """Public: the confirmation link from the sign-up email lands here."""
    rec = db.document(_verify_key(body.token))
    if not rec:
        raise ApiError(400, "That confirmation link is not recognised. Ask for a new one from your account page.")
    if rec.get("usedAt"):
        return {"verified": True, "email": rec["email"], "already": True}
    if datetime.fromisoformat(rec["expiresAt"].replace("Z", "+00:00")) <= utcnow():
        raise ApiError(400, "That confirmation link has expired. Ask for a new one from your account page.")
    user = db.one_doc("SELECT doc FROM users WHERE id=?", (rec["userId"],))
    # A link for an address the account no longer uses confirms nothing.
    if user is None or (user.get("email") or "").lower() != rec["email"].lower():
        raise ApiError(400, "That confirmation link is no longer valid.")
    now = iso(utcnow())
    db.patch_doc("users", rec["userId"], {"emailVerified": True, "emailVerifiedAt": now})
    db.put_document(_verify_key(body.token), {**rec, "usedAt": now})
    audit.record(Actor(rec["userId"], rec["email"], (user.get("roles") or ["patient"])[0],
                       user.get("tenantId") or "t_solo", ""),
                 "user.email_verified", rec["email"], tenant_id=user.get("tenantId") or "t_solo", ip="link")
    return {"verified": True, "email": rec["email"], "already": False}


@router.get("/auth/email/status")
def email_status(actor: Actor = Depends(current_actor)):
    """Whether the signed-in account's address is confirmed. `verified` is null
    for accounts that never needed it (seeded demo identities, invited staff)."""
    user = db.one_doc("SELECT doc FROM users WHERE id=?", (actor.user_id,)) or {}
    return {"email": actor.email, "verified": user.get("emailVerified"),
            "verifiedAt": user.get("emailVerifiedAt"), "sentAt": user.get("emailVerifySentAt")}


_RESEND_GAP_SECONDS = 60


@router.post("/auth/email/resend", status_code=202)
def resend_verification(background: BackgroundTasks, request: Request, actor: Actor = Depends(current_actor)):
    user = db.one_doc("SELECT doc FROM users WHERE id=?", (actor.user_id,))
    if user is None or user.get("emailVerified") is None:
        raise ApiError(409, "This account does not need email confirmation.")
    if user.get("emailVerified"):
        return {"sent": False, "verified": True}
    sent = user.get("emailVerifySentAt")
    if sent and (utcnow() - datetime.fromisoformat(sent.replace("Z", "+00:00"))).total_seconds() < _RESEND_GAP_SECONDS:
        raise ApiError(429, "A confirmation email was sent a moment ago. Check your inbox, then try again in a minute.")
    link = issue_verify_link(actor.user_id, user["email"])
    background.add_task(notify.email_verification, user["email"], user.get("name"), link,
                        notify.lang_of(user.get("lang")))
    audit.record(actor, "user.email_verify_sent", user["email"], tenant_id=actor.tenant_id,
                 ip=request.client.host if request.client else "unknown")
    return {"sent": True, "verified": False}


@router.post("/auth/password/forgot", status_code=202)
def forgot_password(body: ForgotPasswordRequest, request: Request, background: BackgroundTasks):
    """Start a password reset.

    Patients and self-serve clinicians get a reset link by email straight away.
    Hospital staff are reset by their administrator, so the request goes to
    the admin's queue. The answer is the same whether or not the address has
    an account: a different reply for a known address would enumerate emails.
    The reset email is sent after the reply goes out, so a slow mail server
    does not make known addresses answer more slowly than unknown ones.
    """
    email = body.email.strip().lower()
    row = db.connect().execute(
        "SELECT user_id, role, tenant_id FROM credentials WHERE email=?", (email,)).fetchone()
    if row is not None and _self_service_reset(row["role"], row["tenant_id"]):
        background.add_task(issue_reset_link, row["user_id"], email, body.lang)
        audit.record(Actor(row["user_id"], email, row["role"], row["tenant_id"], ""),
                     "user.password_reset_link", email, tenant_id=row["tenant_id"],
                     ip=request.client.host if request.client else "unknown")
    elif row is not None:
        conn = db.connect()
        open_already = conn.execute(
            "SELECT 1 FROM service_requests WHERE requester=? AND kind='password_reset_request'"
            " AND status='open'", (email,)).fetchone()
        if not open_already:
            doc = {
                "id": f"rq_{uuid.uuid4().hex[:10]}", "kind": "password_reset_request",
                "label": "Password reset request", "detail": "Asked from the sign-in page.",
                "ref": email, "status": "open", "urgent": False, "requestedAt": iso(utcnow()),
                "requestedBy": email, "requestedByEmail": email, "tenantId": row["tenant_id"],
            }
            conn.execute(
                "INSERT INTO service_requests (id, tenant_id, requester, kind, status, created_at, doc)"
                " VALUES (?,?,?,?,?,?,?)",
                (doc["id"], row["tenant_id"], email, doc["kind"], "open", doc["requestedAt"], json.dumps(doc)),
            )
            conn.commit()
            audit.record(Actor(row["user_id"], email, row["role"], row["tenant_id"], ""),
                         "user.password_reset_request", email, tenant_id=row["tenant_id"],
                         ip=request.client.host if request.client else "unknown")
    return {"message": FORGOT_MESSAGE}


@router.post("/auth/password/reset")
def reset_password_with_token(body: ResetPasswordRequest, request: Request):
    """Choose a new password from an emailed reset link. One use, 60 minutes.
    Every session is ended and any lockout on the address is lifted."""
    digest = hashlib.sha256(body.token.encode()).hexdigest()
    conn = db.connect()
    row = conn.execute("SELECT user_id, email, expires_at, used_at FROM password_resets WHERE token_hash=?",
                       (digest,)).fetchone()
    expired = row is None or bool(row["used_at"]) or datetime.fromisoformat(
        row["expires_at"].replace("Z", "+00:00")) <= utcnow()
    cred = None if expired else conn.execute(
        "SELECT role, tenant_id FROM credentials WHERE user_id=?", (row["user_id"],)).fetchone()
    if cred is None:
        raise ApiError(400, "This reset link has expired or has already been used. Ask for a new one.")
    conn.execute("UPDATE credentials SET password_hash=? WHERE user_id=?",
                 (hash_password(body.new_password), row["user_id"]))
    conn.execute("UPDATE password_resets SET used_at=? WHERE token_hash=?", (iso(utcnow()), digest))
    conn.commit()
    end_sessions(row["email"])
    _throttle_clear(row["email"])
    audit.record(Actor(row["user_id"], row["email"], cred["role"], cred["tenant_id"], ""),
                 "user.password_reset_done", row["email"], tenant_id=cred["tenant_id"],
                 ip=request.client.host if request.client else "unknown")
    return {"reset": True, "message": "Your password has been changed. Sign in with the new one."}


@router.post("/auth/logout", status_code=204)
def logout(actor: Actor = Depends(current_actor)):
    conn = db.connect()
    conn.execute("DELETE FROM sessions WHERE token=?", (actor.token,))
    conn.commit()
    session_cookie.forget()


@router.post("/auth/elevate")
def elevate(body: ElevateRequest, request: Request, actor: Actor = Depends(current_actor)):
    """Break-glass elevation: time-boxed, reasoned, ticketed and audited (§4.8).

    The reason and ticket are mandatory at the schema level, and the grant is
    written to the audit log before it is usable — an elevation nobody can
    review afterwards is not a control.
    """
    rbac.require_elevatable(actor)

    grant = {
        "reason": body.reason,
        "ticket": body.ticket,
        "grantedAt": iso(utcnow()),
        "expiresAt": iso(expiry(body.ttl_minutes / 60)),
    }
    if body.grant_id:
        approved = db.one_doc("SELECT doc FROM break_glass WHERE id=?", (body.grant_id,))
        if approved is None:
            raise ApiError(404, "No such break-glass grant.")
        # Live grants record the requester's email; seeded ones their name.
        if approved["requestedBy"] not in {actor.email, display_name(actor)}:
            raise ApiError(403, "That grant was requested by someone else.")
        if approved["status"] != "active":
            raise ApiError(409, f"That grant is {approved['status'].replace('_', ' ')}, not active.")
        grant_expiry = datetime.fromisoformat(approved["expiresAt"].replace("Z", "+00:00"))
        if grant_expiry <= utcnow():
            raise ApiError(409, "That grant has expired. Request access again.")
        # The approved grant, not the form, sets the terms: its reason, its
        # ticket, its patient, and an expiry no later than its own.
        grant.update({"reason": approved["reason"], "ticket": approved["ticket"],
                      "grantId": approved["id"], "patientRef": approved["patientRef"],
                      "tenantId": approved["tenantId"],
                      "expiresAt": iso(min(expiry(body.ttl_minutes / 60), grant_expiry))})
    conn = db.connect()
    conn.execute("UPDATE sessions SET elevation=? WHERE token=?", (json.dumps(grant), actor.token))
    conn.commit()

    audit.record(
        actor, "break_glass.invoke",
        f"session:{actor.user_id}" + (f" · grant:{grant['grantId']}" if body.grant_id else ""),
        reason=grant["reason"], ip=request.client.host if request.client else "unknown",
        platform=actor.is_platform,
    )
    return {"elevation": grant}


@router.delete("/auth/elevate", status_code=204)
def drop_elevation(actor: Actor = Depends(current_actor)):
    conn = db.connect()
    conn.execute("UPDATE sessions SET elevation=NULL WHERE token=?", (actor.token,))
    conn.commit()


@router.get("/auth/roles")
def roles(_: Actor = Depends(current_actor)):
    """Role catalog + permission matrix — what /design/permissions renders.

    Authenticated: it carries the demo identity directory (names and email
    addresses), and the public sign-in page has no reason to hand that to an
    unauthenticated caller. The invite-acceptance screen gets the one role it
    needs from `GET /auth/invite/{token}`, which is public by necessity.
    """
    payload = db.document("rbac") or {}
    return {
        "roles": payload.get("roles", {}),
        "matrix": payload.get("matrix", {}),
        "permissions": payload.get("permissions", []),
        "demo_identities": db.document("demo_identity") or {},
    }
