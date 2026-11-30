"""Sign-up on hold (manager, 26 Nov 2026): the API refuses self-serve sign-up
unless ESAP_SIGNUP_OPEN is set, so the waitlist cannot be bypassed by calling
the endpoint directly. Sign-in for existing accounts is unaffected."""

from app.seed import DEMO_PASSWORD

H = {"X-ESAP-Client": "web"}
BODY = {"name": "QA synthetic test", "email": "hold-check@esap-qa.example", "password": "a-long-test-password-1",
        "role": "physician", "licence_number": "QA-1"}


def test_signup_refused_while_on_hold(client, monkeypatch):
    monkeypatch.setenv("ESAP_SIGNUP_OPEN", "0")
    r = client.post("/api/v1/auth/signup", json=BODY, headers=H)
    assert r.status_code == 403
    assert "waitlist" in r.text


def test_signup_off_by_default(client, monkeypatch):
    monkeypatch.delenv("ESAP_SIGNUP_OPEN", raising=False)
    assert client.post("/api/v1/auth/signup", json=BODY, headers=H).status_code == 403


def test_existing_accounts_still_sign_in_while_on_hold(client, monkeypatch):
    monkeypatch.setenv("ESAP_SIGNUP_OPEN", "0")
    r = client.post("/api/v1/auth/login", json={"email": "amara.okonkwo@styves.example", "password": DEMO_PASSWORD},
                    headers=H)
    assert r.status_code == 200
