"""Regressions for the 30 Nov 2026 live feature test (G1 and G8)."""

from __future__ import annotations

import uuid

import pytest

from app.config import settings


def _admit(client, headers: dict, **over):
    body = {"mrn": f"QA-{uuid.uuid4().hex[:6]}", "name": "Synthetic Patient", "age": 60, "sex": "F",
            "unit_id": "u_4w", "bed": "4-12"}
    body.update(over)
    return client.post("/api/v1/encounters", headers=headers, json=body)


# --- G1: an email address as MRN or name, and junk bed labels ---------------

@pytest.mark.parametrize("field,value", [
    ("mrn", "atik@example.com"),       # an email in the MRN field (seen on production)
    ("mrn", "MRN 123"),                 # space
    ("mrn", "-"),
    ("name", "delia.salib@example.com"),  # an email as the patient's name (seen on production)
    ("name", "x"),
    ("name", "1234"),
    ("bed", "-"),
    ("bed", "4--16"),                   # doubled separator (seen on production)
    ("bed", "�"),                 # replacement character (seen on production)
    ("bed", "-12"),
])
def test_admit_rejects_bad_identifiers(client, auth, field, value):
    r = _admit(client, auth("physician"), **{field: value})
    assert r.status_code == 422, r.text


@pytest.mark.parametrize("field,value", [
    ("mrn", "MRN-QA3011"), ("mrn", "SW/2026/0042"), ("mrn", "98765432"),
    ("name", "Amara Okonkwo"), ("name", "سارة العتيبي"), ("name", "Jean-Luc O'Neil"),
    ("bed", "4-12"), ("bed", "SW-1"), ("bed", "ICU 3B"), ("bed", ""),
])
def test_admit_accepts_real_identifiers(client, auth, field, value):
    r = _admit(client, auth("physician"), **{field: value})
    assert r.status_code == 201, r.text


def test_admit_trims_and_stores_clean_values(client, auth):
    h = auth("physician")
    r = _admit(client, h, mrn="  QA-trim-1  ", name="  Mona   Haddad ", bed=" 4-7 ")
    assert r.status_code == 201, r.text
    enc = client.get(f"/api/v1/encounters/{r.json()['id']}", headers=h).json()
    enc = enc.get("encounter", enc)
    assert enc["patient"]["mrn"] == "QA-trim-1"
    assert enc["patient"]["name"] == "Mona Haddad"
    assert enc["bed"] == "4-7"


# --- G8: HSTS on the API when it is served over https -----------------------

@pytest.fixture
def https_settings(monkeypatch):
    monkeypatch.setenv("ESAP_COOKIE_SECURE", "1")
    settings.cache_clear()
    yield
    settings.cache_clear()


def test_api_sends_hsts_over_https(client, https_settings):
    r = client.get("/healthz")
    assert r.headers.get("Strict-Transport-Security") == "max-age=63072000; includeSubDomains"


def test_api_sends_no_hsts_on_plain_http(client):
    settings.cache_clear()
    if settings().cookie_secure:
        pytest.skip("this environment sets ESAP_COOKIE_SECURE")
    assert "Strict-Transport-Security" not in client.get("/healthz").headers
