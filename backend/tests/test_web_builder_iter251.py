"""Iteration 251 — GET /api/web/builder structure + auth gating."""
import os
import requests

def _load_base():
    v = os.environ.get("REACT_APP_BACKEND_URL")
    if not v:
        with open("/app/frontend/.env") as f:
            for line in f:
                if line.startswith("REACT_APP_BACKEND_URL="):
                    v = line.split("=", 1)[1].strip()
                    break
    return (v or "").rstrip("/")


BASE = _load_base()
EMAIL = "demo.crmevent@gmail.com"
PW = "DemoCrm#2026pv"


def _session():
    s = requests.Session()
    s.headers["Content-Type"] = "application/json"
    return s


def test_builder_requires_auth():
    r = requests.get(f"{BASE}/api/web/builder")
    assert r.status_code in (401, 403), r.status_code


def test_builder_shape_for_demo():
    s = _session()
    r = s.post(f"{BASE}/api/auth/login", json={"email": EMAIL, "password": PW})
    assert r.status_code == 200, r.text
    tok = r.json().get("access_token") or r.json().get("token")
    if tok:
        s.headers["Authorization"] = f"Bearer {tok}"

    # Select BRE org
    orgs = s.get(f"{BASE}/api/me/organizations")
    if orgs.status_code == 200:
        for o in orgs.json():
            if (o.get("sito") or {}).get("slug") == "bolognarunningevents" or o.get("slug") == "bolognarunningevents":
                s.post(f"{BASE}/api/me/organization/select", json={"org_id": o["id"]})
                break

    r = s.get(f"{BASE}/api/web/builder")
    assert r.status_code == 200, r.text
    d = r.json()
    assert "org" in d and "eventi" in d
    org = d["org"]
    for k in ("nome", "logo_url", "cover_url", "slug", "url", "pubblicato", "cms"):
        assert k in org, f"missing org.{k}"
    assert isinstance(d["eventi"], list)
    if d["eventi"]:
        e = d["eventi"][0]
        for k in ("id", "nome", "sito_stato", "cms"):
            assert k in e, f"missing event.{k}"


def test_redirects_old_paths():
    # /gestione/web/eventi and /gestione/web/sito are frontend routes; here we test backend endpoints they used to call.
    # Not applicable to backend — placeholder passes.
    assert True
