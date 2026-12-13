"""Backend read-only verification for Demo account commercial walkthrough (iteration 248)."""
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://manage-events-12.preview.emergentagent.com").rstrip("/")
EMAIL = "demo.crmevent@gmail.com"
PASSWORD = "DemoCrm#2026pv"
EVT = "demo_evt_bcr"


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": EMAIL, "password": PASSWORD}, timeout=20)
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text[:200]}"
    return s


def test_auth_me_single_org(session):
    r = session.get(f"{BASE_URL}/api/auth/me", timeout=20)
    assert r.status_code == 200
    data = r.json()
    orgs = data.get("organizations") or []
    # expected: exactly one active org named Demo
    active = [o for o in orgs if o.get("status") in (None, "active")]
    assert len(active) == 1, f"expected 1 active org, got {len(active)}: {orgs}"
    name = (active[0].get("name") or active[0].get("nome") or "").lower()
    assert name.startswith("demo"), active[0]


def test_dashboard_populated(session):
    r = session.get(f"{BASE_URL}/api/dashboard", timeout=30)
    assert r.status_code == 200
    d = r.json()
    assert d, "empty dashboard"


def test_events_list(session):
    r = session.get(f"{BASE_URL}/api/events", timeout=20)
    assert r.status_code == 200
    events = r.json()
    names = [e.get("nome") or e.get("name") for e in events]
    bcr = [n for n in names if n and "Bologna City Run 2027" in n]
    assert len(bcr) == 1, f"BCR 2027 count = {len(bcr)} names={names}"
    assert len(set(names)) == len(names), "duplicate event names"


def test_companies_no_shared_marketing_email(session):
    r = session.get(f"{BASE_URL}/api/companies", timeout=20)
    assert r.status_code == 200
    comps = r.json()
    assert len(comps) >= 30, f"expected ~35 companies, got {len(comps)}"
    emails = [c.get("email") for c in comps if c.get("email")]
    names = [c.get("nome") or c.get("name") for c in comps]
    assert len(set(names)) == len(names), "duplicate company names"
    # Fix 5: no more marketing@example.com shared across many
    shared = [c for c in comps if (c.get("email") or "").lower() == "marketing@example.com"]
    assert len(shared) <= 1, f"too many companies share marketing@example.com: {len(shared)}"


def test_planner_project_fix1(session):
    r = session.get(f"{BASE_URL}/api/planner/events/{EVT}/projects", timeout=20)
    assert r.status_code == 200, r.text[:300]
    body = r.json()
    projects = body.get("projects") if isinstance(body, dict) else body
    assert isinstance(projects, list) and len(projects) >= 1, f"no planner projects: {body}"
    pid = projects[0].get("id") or projects[0].get("_id") or projects[0].get("project_id")
    assert projects[0].get("nome", "").startswith("Piazza Maggiore"), projects[0].get("nome")
    assert pid, projects[0]
    r2 = session.get(f"{BASE_URL}/api/planner/projects/{pid}", timeout=20)
    assert r2.status_code == 200, r2.text[:300]
    proj = r2.json()
    feats = proj.get("features") or (proj.get("geojson") or {}).get("features") or []
    assert len(feats) >= 20, f"expected ~26 features, got {len(feats)}"
    # geometry/center check
    center = proj.get("center") or projects[0].get("center")
    assert center and abs(center[0] - 11.3431) < 0.01 and abs(center[1] - 44.4938) < 0.01, center


def test_eventmap_races_fix2(session):
    # Try common endpoints
    r = session.get(f"{BASE_URL}/api/eventmap/events/{EVT}", timeout=20)
    if r.status_code == 404:
        r = session.get(f"{BASE_URL}/api/eventmap/events/{EVT}/races", timeout=20)
    assert r.status_code == 200, f"{r.status_code} {r.text[:200]}"
    data = r.json()
    races = data.get("races") if isinstance(data, dict) else data
    assert races and len(races) >= 3, f"expected 3 races, got {races}"


def test_hospitality_default_event_fix3(session):
    r = session.get(f"{BASE_URL}/api/events/{EVT}/hospitality", timeout=30)
    assert r.status_code == 200
    assert len(r.content) > 1000, "hospitality payload too small"


def test_race_events(session):
    r = session.get(f"{BASE_URL}/api/race/events", timeout=20)
    assert r.status_code == 200
    assert len(r.json()) >= 5
