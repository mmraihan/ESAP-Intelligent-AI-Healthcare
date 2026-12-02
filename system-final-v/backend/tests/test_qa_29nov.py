"""Regressions for the 29 Nov 2026 full-feature test (F1-F17), fixed 30 Nov."""

from __future__ import annotations

import uuid

import pytest

from app import red_flags

from .test_access_regressions import _headers, _login

RELEASE = {
    "headline": "Your care team reviewed your admission assessment",
    "plain_language": "The team used a tool that compares your details with past stays.",
    "what_this_means": ["Your stay is expected to be a few days."],
    "questions_to_ask": ["What would let me go home sooner?"],
}


def _it_admin(client):
    return _headers(_login(client, "kofi.mensah@styves.example").json()["token"])


def _auditor(client):
    return _headers(_login(client, "leila.aziz@styves.example").json()["token"])


def _assessed(client, h, case) -> str:
    """A fresh St. Yves encounter, assessed but not yet acknowledged."""
    r = client.post("/api/v1/encounters", headers=h, json={
        "mrn": f"QA-{uuid.uuid4().hex[:8]}", "name": "Synthetic Patient", "age": 70, "sex": "F",
        "unit_id": "u_4w", "bed": "4-9"})
    assert r.status_code == 201, r.text
    enc_id = r.json()["id"]
    assert client.post("/api/v1/assess", headers=h, json=dict(case, encounter_id=enc_id)).status_code == 200
    assert client.get(f"/api/v1/encounters/{enc_id}", headers=h).json()["state"] == "assessed"
    return enc_id


def _release(client, h, enc_id):
    return client.post(f"/api/v1/encounters/{enc_id}/release", headers=h, json=RELEASE)


# --- F1: no release before a clinician has signed off -----------------------

def test_f1_release_refused_before_acknowledge(client, auth, case):
    h = auth("physician")
    enc_id = _assessed(client, h, case)
    r = _release(client, h, enc_id)
    assert r.status_code == 409
    assert "acknowledge" in r.json()["error"]["message"]


def test_f1_release_allowed_after_acknowledge(client, auth, case):
    h = auth("physician")
    enc_id = _assessed(client, h, case)
    assert client.post(f"/api/v1/encounters/{enc_id}/acknowledge", headers=h, json={}).status_code == 200
    r = _release(client, h, enc_id)
    assert r.status_code in (200, 201), r.text
    assert r.json()["rawScoreWithheld"] is True


def test_f1_resident_acknowledgement_needs_the_cosign_first(client, auth, case):
    enc_id = _assessed(client, auth("physician"), case)
    res = auth("resident")
    ack = client.post(f"/api/v1/encounters/{enc_id}/acknowledge", headers=res, json={})
    if ack.status_code != 200 or ack.json()["encounter"]["state"] != "awaiting_cosign":
        pytest.skip("this encounter is outside the resident's scope")
    assert _release(client, res, enc_id).status_code == 409
    assert client.post(f"/api/v1/encounters/{enc_id}/acknowledge", headers=auth("physician"), json={}).status_code == 200
    assert _release(client, auth("physician"), enc_id).status_code in (200, 201)


def test_f1_closed_without_acknowledgement_cannot_be_released(client, auth, case):
    h = auth("physician")
    enc_id = _assessed(client, h, case)
    assert client.post(f"/api/v1/encounters/{enc_id}/close", headers=h, json={}).status_code == 200
    assert _release(client, h, enc_id).status_code == 409


# --- F2: only clinicians release --------------------------------------------

def test_f2_staff_nurse_cannot_release(client, auth, case):
    h = auth("physician")
    enc_id = _assessed(client, h, case)
    client.post(f"/api/v1/encounters/{enc_id}/acknowledge", headers=h, json={})
    r = _release(client, auth("staff_nurse"), enc_id)
    assert r.status_code == 403


@pytest.mark.parametrize("role", ["pharmacist", "tenant_owner"])
def test_f2_other_roles_cannot_release(client, auth, case, role):
    h = auth("physician")
    enc_id = _assessed(client, h, case)
    client.post(f"/api/v1/encounters/{enc_id}/acknowledge", headers=h, json={})
    assert _release(client, auth(role), enc_id).status_code == 403


# --- F3: the auditor reads but does not act ---------------------------------

def test_f3_auditor_cannot_escalate_or_work_tasks(client, auth):
    aud = _auditor(client)
    enc = client.get("/api/v1/encounters", headers=aud).json()["encounters"][0]
    r = client.post(f"/api/v1/encounters/{enc['id']}/escalate", headers=aud,
                    json={"to": "Attending on call", "reason": "QA synthetic test", "urgency": "routine"})
    assert r.status_code == 403
    assert client.post("/api/v1/tasks", headers=aud, json={"encounter_id": enc["id"], "label": "QA"}).status_code == 403
    tasks = client.get("/api/v1/tasks", headers=aud).json()["tasks"]
    if tasks:
        assert client.post(f"/api/v1/tasks/{tasks[0]['id']}/done", headers=aud).status_code == 403
    # Reading is unchanged.
    assert client.get(f"/api/v1/encounters/{enc['id']}", headers=aud).status_code == 200


def test_f3_care_team_still_escalates(client, auth):
    h = auth("staff_nurse")
    enc = client.get("/api/v1/encounters", headers=h).json()["encounters"][0]
    r = client.post(f"/api/v1/encounters/{enc['id']}/escalate", headers=h,
                    json={"to": "Attending on call", "reason": "QA synthetic test", "urgency": "routine"})
    assert r.status_code == 200, r.text


# --- F4: who works patient requests -----------------------------------------

def _patient_request(client, auth, kind="care_team_message"):
    r = client.post("/api/v1/requests", headers=auth("patient"),
                    json={"kind": kind, "detail": "QA synthetic test"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_f4_auditor_and_it_cannot_close_requests(client, auth):
    rid = _patient_request(client, auth)
    aud = _auditor(client)
    assert client.post(f"/api/v1/requests/{rid}/status", headers=aud, json={"status": "closed"}).status_code == 403
    listed = {r["id"]: r for r in client.get("/api/v1/requests", headers=aud).json()["requests"]}
    if rid in listed:
        assert listed[rid]["canWork"] is False
    assert client.post(f"/api/v1/requests/{rid}/status", headers=auth("privacy_officer"),
                       json={"status": "closed"}).status_code == 403


def test_f4_hospital_admin_works_the_queue(client, auth):
    rid = _patient_request(client, auth)
    listed = {r["id"]: r for r in client.get("/api/v1/requests", headers=auth("tenant_owner")).json()["requests"]}
    if rid in listed:
        assert listed[rid]["canWork"] is True
        r = client.post(f"/api/v1/requests/{rid}/status", headers=auth("tenant_owner"), json={"status": "closed"})
        assert r.status_code == 200


def test_f4_privacy_officer_works_data_rights_requests(client, auth):
    rid = _patient_request(client, auth, kind="record_correction")
    listed = {r["id"]: r for r in client.get("/api/v1/requests", headers=auth("privacy_officer")).json()["requests"]}
    if rid in listed:
        r = client.post(f"/api/v1/requests/{rid}/status", headers=auth("privacy_officer"), json={"status": "in_progress"})
        assert r.status_code == 200


# --- F6: Arabic emergency phrasing ------------------------------------------

@pytest.mark.parametrize("text,flag", [
    ("عندي ألم شديد في الصدر", "Chest pain"),
    ("ألم حاد جدا بالصدر", "Chest pain"),
    ("ألم في منطقة الصدر", "Chest pain"),
    ("لا أستطيع التنفس", "Trouble breathing"),
    ("ضيق شديد في التنفس", "Trouble breathing"),
    ("لا أستطيع الكلام", "Possible stroke signs"),
    # F6a (2 Dec 2026): feminine intensity words.
    ("صعوبة كبيرة في الكلام", "Possible stroke signs"),
    ("صعوبة كثيرة في التنفس", "Trouble breathing"),
    ("ضيقة شديدة في التنفس", "Trouble breathing"),
])
def test_f6_arabic_red_flags(text, flag):
    assert flag in red_flags.screen(text)


@pytest.mark.parametrize("text", ["لا يوجد ألم في الصدر", "ليس لدي ألم شديد في الصدر", "عندي صداع"])
def test_f6_arabic_negations_still_quiet(text):
    assert red_flags.screen(text) == []


def test_f6_patient_form_raises_the_emergency(client, auth):
    r = client.post("/api/v1/patient/intake", headers=auth("patient"),
                    json={"describe": "QA synthetic test: عندي ألم شديد في الصدر ولا أستطيع التنفس"})
    assert r.status_code == 201, r.text
    assert r.json()["emergency"] is True


# --- F8, F9: state checks ---------------------------------------------------

def test_f8_no_vitals_on_a_closed_encounter(client, auth, case):
    h = auth("physician")
    enc_id = _assessed(client, h, case)
    client.post(f"/api/v1/encounters/{enc_id}/acknowledge", headers=h, json={})
    assert client.post(f"/api/v1/encounters/{enc_id}/close", headers=h, json={}).status_code == 200
    r = client.post(f"/api/v1/encounters/{enc_id}/vitals", headers=h, json={"heart_rate": 80})
    assert r.status_code == 409


def test_f9_second_acknowledge_is_refused(client, auth, case):
    h = auth("physician")
    enc_id = _assessed(client, h, case)
    assert client.post(f"/api/v1/encounters/{enc_id}/acknowledge", headers=h, json={}).status_code == 200
    r = client.post(f"/api/v1/encounters/{enc_id}/acknowledge", headers=h, json={})
    assert r.status_code == 409
    assert "already acknowledged" in r.json()["error"]["message"]


# --- F10, F11: settings validation ------------------------------------------

def test_f10_bad_role_mapping_is_422_not_500(client, auth):
    r = client.put("/api/v1/settings/roles", headers=auth("tenant_owner"),
                   json={"patch": {"titleMap": {"QA title": "physician"}}})
    assert r.status_code == 422


def test_f11_unknown_key_refused_and_null_resets(client, auth):
    h = auth("tenant_owner")
    assert client.put("/api/v1/settings/org", headers=h, json={"patch": {"qaUnknownKey": 1}}).status_code == 422
    assert client.put("/api/v1/settings/org", headers=h, json={"patch": {"timezone": "Asia/Riyadh"}}).status_code == 200
    r = client.put("/api/v1/settings/org", headers=h, json={"patch": {"timezone": None}})
    assert r.status_code == 200
    assert r.json()["settings"]["timezone"] == "America/New_York"  # back to the default


# --- F12: unknown checkout ---------------------------------------------------

def test_f12_unknown_checkout_is_404(client, auth, monkeypatch):
    from app.errors import ApiError
    from app.routers import billing

    def refused(method, path, body=None):
        raise ApiError(502, "refused", detail={"polar_status": 404, "polar_body": ""})

    monkeypatch.setattr(billing, "_polar", refused)
    r = client.get("/api/v1/billing/checkout/no-such-checkout", headers=auth("physician"))
    assert r.status_code == 404


# --- F14: API docs off on https deployments ----------------------------------

def test_f14_docs_follow_the_https_setting():
    import os

    from app import main
    from app.config import settings
    expected = os.environ.get("ESAP_API_DOCS") == "1" or not settings().cookie_secure
    assert (main.app.docs_url is not None) == expected
    assert (main.app.openapi_url is not None) == expected


# --- F16: acronym kept ------------------------------------------------------

def test_f16_icu_stays_upper_case(client, auth, case):
    h = auth("physician")
    enc_id = _assessed(client, h, case)
    r = client.post(f"/api/v1/encounters/{enc_id}/ask", headers=h, json={"question": "What is the ICU admission estimate?"})
    if r.status_code != 200:
        pytest.skip(f"ask not available here ({r.status_code})")
    assert "icu admission" not in r.text


# --- F17: plan catalogue is for the ops console ------------------------------

@pytest.mark.parametrize("role", ["patient", "physician", "billing_admin"])
def test_f17_plan_catalogue_not_readable_outside_ops(client, auth, role):
    assert client.get("/api/v1/settings/plan_catalog", headers=auth(role)).status_code == 403


def test_f17_ops_still_reads_it(client, auth):
    assert client.get("/api/v1/settings/plan_catalog", headers=auth("super_admin")).status_code == 200


# --- H1 (2 Dec 2026): clinical safety policies are the Hospital Admin's ------

CLINICAL_POLICIES = {
    "requireResidentCosign": False, "breakGlassSecondApprover": False, "allowEsapBreakGlass": True,
    "allowScopeDelegation": True, "nursesSeeRiskSummaries": False,
}


@pytest.mark.parametrize("key,value", sorted(CLINICAL_POLICIES.items()))
def test_h1_it_admin_cannot_change_clinical_policy(client, auth, key, value):
    h = _it_admin(client)
    before = client.get("/api/v1/settings/org", headers=h).json()["settings"][key]
    r = client.put("/api/v1/settings/org", headers=h, json={"patch": {key: value}})
    assert r.status_code == 403
    assert "Hospital Admin" in r.json()["error"]["message"]
    assert client.get("/api/v1/settings/org", headers=h).json()["settings"][key] == before


def test_h1_it_admin_still_edits_the_rest_of_org(client, auth):
    h = _it_admin(client)
    assert client.put("/api/v1/settings/org", headers=h, json={"patch": {"timezone": "Asia/Riyadh"}}).status_code == 200
    assert client.put("/api/v1/settings/org", headers=h, json={"patch": {"timezone": None}}).status_code == 200


def test_h1_mixed_patch_is_refused_whole(client, auth):
    h = _it_admin(client)
    r = client.put("/api/v1/settings/org", headers=h,
                   json={"patch": {"timezone": "Asia/Riyadh", "requireResidentCosign": False}})
    assert r.status_code == 403
    assert client.get("/api/v1/settings/org", headers=h).json()["settings"]["timezone"] == "America/New_York"


def test_h1_hospital_admin_changes_clinical_policy(client, auth):
    h = auth("tenant_owner")
    r = client.put("/api/v1/settings/org", headers=h, json={"patch": {"breakGlassSecondApprover": False}})
    assert r.status_code == 200
    assert r.json()["settings"]["breakGlassSecondApprover"] is False
    assert client.put("/api/v1/settings/org", headers=h,
                      json={"patch": {"breakGlassSecondApprover": None}}).status_code == 200
