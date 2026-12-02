"""ESAP backend — the API behind system-final-v/frontend.

    uvicorn app.main:app --reload --port 8000

Four surfaces on one deployable, which is a development convenience and not the
production topology: §11.1 requires three separate bundles (a guest-reachable
clinical app, a tenant-walled admin console, and an ops console that is not on
public DNS). The routers are already split along those lines, so splitting the
deployable is a build-config change. Until then the tenant wall is enforced in
`deps.tenant_scope` and `rbac.require`, not by network separation.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
import logging
import os
import uuid

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from . import db, errors, predictors, session_cookie
from .deps import Actor, current_actor
from .config import settings
from .routers import (
    admin, admin_config, auth, billing, bootstrap, catalog, chat, clinical, clinical_ops,
    exports, ops, ops_incidents, ops_people, patient, patient_ops, privacy, requests,
    settings as settings_router, support, waitlist, workspace,
)
from .assembler import PLACEHOLDER_DISCLAIMER
from .seed import ensure_seeded
from .security import iso, utcnow

def _configure_logging() -> None:
    """Send the app's own `esap.*` loggers (mail, retention) to stderr.

    Uvicorn configures only its own loggers, so without this an "email kept in
    the outbox" or "mail to … failed" line was never printed. ESAP_LOG_LEVEL
    sets the level (default INFO). Idempotent: reloads do not add handlers.
    """
    logger = logging.getLogger("esap")
    if any(getattr(h, "_esap", False) for h in logger.handlers):
        return
    handler = logging.StreamHandler()
    handler._esap = True  # type: ignore[attr-defined]
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(os.environ.get("ESAP_LOG_LEVEL", "INFO").upper())
    logger.propagate = False


_configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # A lifespan handler rather than @app.on_event("startup"), which newer
    # Starlette releases deprecate. Seeding and the retention scheduler must
    # run on every start.
    startup()
    yield


# QA F14 (29 Nov 2026): /docs and /openapi.json listed every route to anyone.
# They stay on for local development; a deployment served over https
# (ESAP_COOKIE_SECURE) turns them off unless ESAP_API_DOCS=1.
_API_DOCS = os.environ.get("ESAP_API_DOCS", "").strip().lower() in {"1", "true", "yes"} or not settings().cookie_secure

app = FastAPI(
    lifespan=lifespan,
    docs_url="/docs" if _API_DOCS else None,
    redoc_url="/redoc" if _API_DOCS else None,
    openapi_url="/openapi.json" if _API_DOCS else None,
    title="Rasdiya — API",
    version="1.0.0",
    description=(
        "Clinical decision support at hospital intake. Every feature is cut at "
        "t0 = admission; audit covariates are captured for fairness reporting and "
        "are never model inputs. Decision support only — not autonomous diagnosis."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings().cors_origins,
    allow_origin_regex=settings().cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

errors.install(app)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    """One id per request, echoed on the error envelope and the audit row.

    Also sets or clears the HttpOnly session cookie when a route issued or
    ended a session, and adds the API's security headers (QA issue 13).
    """
    request.state.request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    box = session_cookie.begin()
    response = await call_next(request)
    response.headers["x-request-id"] = request.state.request_id
    session_cookie.apply(box, request, response)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Cache-Control", "no-store")
    # QA G8 (30 Nov 2026): the website sent HSTS but the API did not. Only when the
    # deployment is served over https (ESAP_COOKIE_SECURE), so local http dev is unaffected.
    if settings().cookie_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")
    return response


def startup() -> None:
    ensure_seeded()
    _schedule_retention()


def _schedule_retention() -> None:
    """Run the retention purge every ESAP_RETENTION_INTERVAL_HOURS (default 24;
    0 turns it off). First run five minutes after start (QA issue 9)."""
    import logging
    import os
    import threading

    hours = float(os.environ.get("ESAP_RETENTION_INTERVAL_HOURS", "24") or 0)
    if hours <= 0:
        return

    def tick(delay: float) -> None:
        def run() -> None:
            try:
                db.reset_connection()
                privacy.run_purge(None, "scheduler", "schedule")
            except Exception:  # noqa: BLE001 - a failed run must not stop the next one
                logging.getLogger("esap.retention").exception("retention purge failed")
            tick(hours * 3600)
        timer = threading.Timer(delay, run)
        timer.daemon = True
        timer.start()

    tick(300)


API = "/api/v1"
for router in (auth.router, bootstrap.router, clinical.router, clinical_ops.router,
               catalog.router, chat.router, admin.router, admin.clinical_router,
               admin_config.router, admin_config.clinical_router, ops.router,
               ops_incidents.router, patient.router, patient_ops.router,
               exports.router, settings_router.router, requests.router, workspace.router,
               ops_people.router, support.router, waitlist.router, billing.router,
               privacy.router):
    app.include_router(router, prefix=API)


@app.get("/healthz", tags=["health"])
def healthz():
    """Liveness. No model load, no DB read — it must answer while degraded."""
    return {"status": "ok"}


@app.get("/readyz", tags=["health"])
def readyz():
    """Readiness: can this process actually serve a request?

    In stub mode that means the database is seeded. In real mode it also means
    every required artifact loaded and its recorded library versions match the
    running interpreter — a version drift silently moves probabilities, so it
    has to fail closed with a 503 rather than serve quietly wrong numbers.
    """
    problems: list[str] = []
    try:
        db.init_schema()
        if not db.is_seeded():
            problems.append("database is not seeded (run: python -m app.seed)")
    except Exception as exc:  # noqa: BLE001
        problems.append(f"database unavailable: {type(exc).__name__}")

    mode = predictors.mode()
    if mode == "real":
        ok, reasons = predictors.backend().ready()
        if not ok:
            problems.extend(reasons)

    body = {"status": "ok" if not problems else "unavailable", "model_mode": mode,
            "problems": problems}
    if problems:
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=503, content=body)
    return body


@app.get("/api/v1/meta", tags=["health"])
def meta(actor: Actor = Depends(current_actor)):
    """What this deployment is, for the client's boot handshake.

    Authenticated, like every other `/v1` route (API_CONTRACT §1). It is only
    metadata, but it names the serving mode and the caller's tenant — an
    unauthenticated probe should not learn which tenant a host serves, or that
    it is running stub predictors. `/healthz` and `/readyz` stay open; those
    are for load balancers and carry nothing about the deployment's contents.
    """
    return {
        "schema_version": "1.0",
        "model_mode": predictors.mode(),
        "disclaimer": (PLACEHOLDER_DISCLAIMER if predictors.mode() != "real" else
                       "Decision support only — assistive and calibrated, not autonomous diagnosis."),
        "guarantees": {
            "features_cut_at_t0": True,
            "audit_covariates_are_model_inputs": False,
            "patient_sees_raw_scores": False,
            "safety_features_gated_by_plan": False,
        },
        "now": iso(utcnow()),
        "active_tenant_id": actor.tenant_id,
    }
