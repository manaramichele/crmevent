"""Ruoli e permessi per organizzazione (membership). Logica pura, senza accesso al DB."""
from typing import Optional

SECTIONS = [
    ("dashboard", "Dashboard"), ("eventi", "Eventi"), ("staff", "Staff / Volontari"),
    ("aziende", "Aziende"), ("anagrafiche", "Anagrafiche"), ("ospitalita", "Ospitalità & Pasti"),
    ("sponsor", "Sponsor & Partner"), ("attivita", "Attività"), ("followup", "Follow-up"),
    ("briefing", "Briefing"), ("mappe", "Percorsi / Mappe GPX"), ("pipeline", "Cronoprogramma"),
    ("team_gruppi", "Team e Gruppi"), ("copertura", "Copertura oraria"), ("turni", "Turni"),
    ("planner", "Event Planner"), ("eventmap", "Event Map"), ("controlroom", "Control Room"),
]
# Sezioni aggiunte dopo: se assenti nei permessi salvati ereditano l'accesso che la persona aveva già.
INHERIT = {"team_gruppi": "staff", "copertura": "staff", "turni": "staff", "planner": "eventi:view", "eventmap": "*", "controlroom": "*"}
# Le nuove sezioni seguono la funzionalità di piano della sezione madre.
PLAN_PARENT = {"team_gruppi": "staff", "copertura": "staff", "turni": "staff", "planner": "eventi", "eventmap": "eventi", "controlroom": "eventi"}
# Permessi delicati: separati e configurabili; per gli account esistenti (valore assente) restano consentiti come prima.
FLAGS = {"bulk_delete": "Eliminazione massiva", "export_personal": "Esportazione dati personali",
         "manage_permissions": "Gestione permessi collaboratori", "send_communications": "Invio comunicazioni"}
FLAG_EXACT = {"/da-classificare/delete": "bulk_delete", "/staff/export-pdf": "export_personal", "/staff/groups-pdf": "export_personal",
              "/staff-coverage/export": "export_personal", "/staff/vol-groups/export": "export_personal", "/iscritti/export": "export_personal",
              "/brevo/availability-test-email": "send_communications", "/integrations/brevo/send-test": "send_communications"}


def flag_for(path: str, method: str):
    if path in FLAG_EXACT:
        return FLAG_EXACT[path]
    if "/assignments/export" in path:
        return "export_personal"
    if method.upper() == "POST" and path.endswith("/send"):
        return "send_communications"
    return None


def plan_sections(secs):
    return tuple(sorted({PLAN_PARENT.get(s, s) for s in secs})) if isinstance(secs, tuple) else secs
SECTION_KEYS = [k for k, _ in SECTIONS]
# Sezioni non più mostrate nell'interfaccia (dati e permessi conservati).
HIDDEN_SECTIONS = {"anagrafiche", "attivita", "followup", "turni", "pipeline"}  # Gantt: permessi dedicati (blocco `gantt`)
ACTIONS = ["view", "create", "edit", "delete"]
ACTION_LABELS = {"view": "Visualizza", "create": "Crea", "edit": "Modifica", "delete": "Elimina"}
ROLES = {"admin_org": "Organizzatore", "user": "Amministratore", "collaboratore": "Collaboratore"}  # solo etichette: i codici tecnici restano invariati
COLLAB_HIDDEN = {"sponsor", "pipeline"}
# Accesso ai Team: "all" | "leader" (solo Team di cui è Team Leader) | "selected" (ids + Team di cui è leader).
# Struttura estendibile in futuro con azioni per Team (es. "actions": [...]).
TEAM_SCOPES = ("all", "leader", "selected")
# Permessi Gantt del Collaboratore (spenti di default). Organizzatore e Amministratore hanno sempre accesso completo.
GANTT_FLAGS = ("create", "edit", "assign", "status", "comms", "deadlines", "phases", "export")
GANTT_SCOPES = ("own", "areas", "all")


def normalize_gantt(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    access = raw.get("access") is True
    scope = raw.get("scope") if raw.get("scope") in GANTT_SCOPES else "own"
    return {"access": access, "scope": scope, "areas": sorted({str(a).strip().lower() for a in (raw.get("areas") or []) if str(a).strip()}) if scope == "areas" else [],
            **{f: access and raw.get(f) is True for f in GANTT_FLAGS}}


# Permessi Team Leader: valgono solo sui Team di cui l'utente è Team Leader. La visualizzazione è garantita dalla nomina.
TL_FLAGS = ("edit_members", "manage_shifts")
# (path template, tipo, solo match esatto)
TL_RULES = [
    ("/events/{event_id}/availabilities", "members", True),
    ("/availabilities/{aid}", "members", True),
    ("/staff", "members", False),
    ("/teams", "view", False),
    ("/persons-enriched", "view", True),
    ("/persons/{person_id}/detail", "view", True),
    ("/dashboard", "view", True),
]


def normalize_tl(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    return {k: raw.get(k) is True for k in TL_FLAGS}


def tl_allows(perm: dict, path: str, action: str) -> bool:
    tl = perm.get("team_leader") or {}
    for prefix, kind, exact in TL_RULES:
        if path == prefix or (not exact and path.startswith(prefix + "/")):
            if action == "view":
                return True
            return {"members": tl.get("edit_members"), "shifts": tl.get("manage_shifts")}.get(kind) is True
    return False


def default_teams(role: str) -> dict:
    return {"scope": "leader" if role == "collaboratore" else "all", "ids": [],
            "manage_staff": True, "manage_volunteers": True}

METHOD_ACTION = {"GET": "view", "HEAD": "view", "POST": "create", "PUT": "edit", "PATCH": "edit", "DELETE": "delete"}

# (prefisso del path template senza /api, sezioni "a|b" | "*" (qualsiasi membro) | None (solo Admin), azione forzata)
# Il primo prefisso che corrisponde vince. Path non mappati => solo Admin Organizzatore (fail-closed).
ROUTE_RULES = [
    ("/settings/lists", "*", None),
    ("/video-support", "*", None),
    ("/demo/", "*", None),
    ("/marketplace", "*", None),
    ("/addons", "*", None),
    ("/eventmap", "eventmap", None),
    ("/iscritti", "*", None),
    ("/saas/", "*", None),
    ("/contracts", "*", None),  # verifica dedicata in contracts.py
    ("/controlroom/events/{event_id}/ops", "*", None),  # permessi e acquisto verificati in controlroom_ops
    ("/controlroom", "controlroom", None),
    ("/planner", "planner", None),
    ("/gantt", "*", None),
    ("/home-dashboard", "dashboard", None),  # verifica dedicata in gantt.py (ruolo + permessi Gantt del Collaboratore)
    ("/events/{event_id}/collaborators", "*", None),  # verifica dedicata in collab_access (manage_permissions)
    ("/event-users", "eventi", "edit"),
    ("/events/{event_id}/activate", None, None),
    ("/events/{event_id}/checkout", None, None),
    ("/events/{event_id}/upgrade", None, None),
    ("/events/{event_id}/calendar-sync", "eventi", "edit"),
    ("/events/{event_id}/pipeline/activate", None, None),
    ("/events/{event_id}/pipeline/recalculate-deadlines", "pipeline", "edit"),
    ("/events/{event_id}/pipeline/keep-deadlines", "pipeline", "edit"),
    ("/events/{event_id}/pipeline", "pipeline", None),
    ("/pipeline/tasks/{task_id}/duplicate", "pipeline", "create"),
    ("/pipeline/", "pipeline", None),
    ("/events/{event_id}/briefing", "briefing", None),
    ("/events/{event_id}/general-briefing", "briefing", None),
    ("/briefing-versions", "briefing", None),
    ("/events/{event_id}/hospitality", "ospitalita", None),
    ("/hospitality", "ospitalita", None),
    ("/lodgings", "ospitalita", None),
    ("/meals", "ospitalita", None),
    ("/structures", "ospitalita", None),
    ("/events/{event_id}/availabilities/confirm-bulk", "staff", "edit"),
    ("/events/{event_id}/availability/link/deactivate", "staff", "edit"),
    ("/events/{event_id}/availabilit", "staff", None),
    ("/availabilities", "staff", None),
    ("/staff/export-pdf", "staff", "view"),
    ("/staff-coverage", "copertura", None),
    ("/staff", "staff", None),
    ("/teams", "team_gruppi", None),
    ("/brevo/availability-template-preview", "staff", "view"),
    ("/maps", "mappe", None),
    ("/events", "eventi", None),
    ("/companies", "aziende", None),
    ("/company-contacts", "aziende", None),
    ("/persons-match", "anagrafiche|staff", "view"),
    ("/persons/{person_id}/invite", "*", None),  # verifica dedicata: permesso send_invites + accesso destinatario
    ("/person-invites", "*", None),
    ("/persons/{person_id}/access", "anagrafiche|staff", "edit"),
    ("/persons", "anagrafiche|staff", None),
    ("/deals", "sponsor", None),
    ("/activities/{rec_id}/calendar", "attivita", "edit"),
    ("/activities", "attivita", None),
    ("/followups/{rec_id}/calendar", "followup", "edit"),
    ("/followups", "followup", None),
    ("/dashboard", "dashboard", None),
    ("/search", "*", None),
    ("/notifications", "*", None),
    ("/my/", "*", None),
    ("/upload", "*", None),
    ("/calendar/feature", "*", None),
]
# Letture comuni a tutti i membri (liste di opzioni, saldo per i messaggi di creazione evento)
READ_ANY_EXACT = {"/settings", "/credits/balance", "/credits/services", "/events"}


def default_permissions(role: str) -> dict:
    if role == "collaboratore":
        return {"sections": {k: ([] if k in COLLAB_HIDDEN else ["view"]) for k in SECTION_KEYS}, "events": "all",
                "teams": default_teams(role), "send_invites": False, "marketplace_purchase": False, "subscription_manage": False, "team_leader": normalize_tl(None),
                "gantt": normalize_gantt(None), **{f: True for f in FLAGS}}
    return {"sections": {k: list(ACTIONS) for k in SECTION_KEYS}, "events": "all", "teams": default_teams(role),
            "send_invites": False, "marketplace_purchase": False, "subscription_manage": False, "team_leader": normalize_tl(None),
            "gantt": normalize_gantt(None), **{f: True for f in FLAGS}}


def normalize_teams(raw, role: str) -> dict:
    if not isinstance(raw, dict) or raw.get("scope") not in TEAM_SCOPES:
        return default_teams(role)
    ids = sorted({str(x) for x in (raw.get("ids") or []) if x}) if raw["scope"] == "selected" else []
    return {"scope": raw["scope"], "ids": ids,
            "manage_staff": raw.get("manage_staff", True) is not False,
            "manage_volunteers": raw.get("manage_volunteers", True) is not False}


def normalize_permissions(raw: Optional[dict], role: str) -> dict:
    """Permessi salvati -> forma canonica. Vuoti/assenti => predefiniti del ruolo (compatibilità)."""
    if not isinstance(raw, dict) or not isinstance(raw.get("sections"), dict):
        return default_permissions(role)
    secs = {}
    src = dict(raw["sections"])
    for k, parent in INHERIT.items():
        if k not in src:
            p, _, only = parent.partition(":")
            src[k] = list(ACTIONS) if p == "*" else [a for a in (src.get(p) or []) if not only or a == only]
    for k in SECTION_KEYS:
        acts = [a for a in ACTIONS if a in (src.get(k) or [])]
        if acts and "view" not in acts:
            acts = ["view"] + acts
        secs[k] = acts
    ev = raw.get("events", "all")
    if ev != "all":
        ev = sorted({str(x) for x in (ev or []) if x})
    return {"sections": secs, "events": ev, "teams": normalize_teams(raw.get("teams"), role),
            "send_invites": raw.get("send_invites") is True, "marketplace_purchase": raw.get("marketplace_purchase") is True,
            "subscription_manage": raw.get("subscription_manage") is True,
            "team_leader": normalize_tl(raw.get("team_leader")), "gantt": normalize_gantt(raw.get("gantt")), **{f: raw.get(f) is not False for f in FLAGS}}  # assente = come prima (consentito)


def effective(membership: dict) -> dict:
    role = (membership or {}).get("role") or "user"
    if role == "admin_org":
        return {"admin": True, "role": role}
    p = normalize_permissions((membership or {}).get("permissions"), role)
    if role == "user":  # Amministratore: Gantt sempre completo
        p["sections"]["pipeline"] = list(ACTIONS)
    elif role == "collaboratore":  # Collaboratore: solo API /gantt con permessi dedicati
        p["sections"]["pipeline"] = []
    states = (membership or {}).get("event_states") or {}
    if p["events"] != "all" and states:  # eventi disattivati/revocati: esclusi dall'accesso, configurazione conservata
        p["events"] = [e for e in p["events"] if (states.get(e) or {}).get("status") not in ("disabled", "revoked")]
    return {"admin": False, "role": role, **p}


def route_rule(path: str, method: str):
    """-> (sezioni, azione). sezioni: tuple | "*" | None (solo Admin)."""
    action = METHOD_ACTION.get(method.upper(), "edit")
    if path in READ_ANY_EXACT and action == "view":
        return "*", action
    for prefix, secs, forced in ROUTE_RULES:
        if path == prefix or path.startswith(prefix if prefix.endswith("/") else prefix):
            if secs is None or secs == "*":
                return secs, forced or action
            return tuple(secs.split("|")), forced or action
    return None, action


def allows(perm: dict, sections, action: str) -> bool:
    if perm.get("admin"):
        return True
    if sections == "*":
        return True
    if not sections:
        return False
    return any(action in (perm.get("sections") or {}).get(s, []) for s in sections)
