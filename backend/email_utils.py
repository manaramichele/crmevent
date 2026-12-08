import os
import re
import ipaddress
import logging
import httpx
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

logger = logging.getLogger("crmevent.email")

EMAIL_BASE_URL = "https://integrations.emergentagent.com"
EMAIL_KEY = os.environ.get("EMERGENT_EMAIL_KEY", "")
EMAIL_FROM_NAME = os.environ.get("EMAIL_FROM_NAME", "CRMEvent")
EMAIL_REPLY_TO = os.environ.get("EMAIL_REPLY_TO")
# Official CRMEvent site logo (public asset served by the deployed frontend). Derived from
# APP_URL so it is always a publicly reachable https URL (preview and production), never a local asset.
_APP_URL = (os.environ.get("APP_URL") or os.environ.get("FRONTEND_URL") or "").rstrip("/")
EMAIL_LOGO_URL = f"{_APP_URL}/logo-crmevent.png" if _APP_URL else "https://crmevent.it/logo-crmevent.png"

# Dedicated provider (Resend, own verified domain crmevent.it). When RESEND_API_KEY
# is set the app sends FROM "CRMEvent <hello@crmevent.it>" (verified domain mailbox).
# Until then it falls back to the managed sender so password-reset/invite emails keep working.
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
EMAIL_FROM_ADDRESS = os.environ.get("EMAIL_FROM_ADDRESS", "hello@crmevent.it")
RESEND_BASE_URL = "https://api.resend.com"

# Brevo (Sendinblue) v3 transactional email. Uses the SAME verified sender
# (CRMEvent <hello@crmevent.it>). Sends ONLY via the transactional endpoint
# /v3/smtp/email: it never adds the recipient to any contact list (an invite is
# not a newsletter subscription). Marketing/event lists remain fully separate.
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
BREVO_EMAIL_URL = "https://api.brevo.com/v3/smtp/email"

# Central switch for the transactional provider. Default "resend" so production
# behaviour is unchanged until the migration is explicitly flipped to "brevo".
# Set EMAIL_PROVIDER=brevo (no code change) to make Brevo primary with Resend fallback.
EMAIL_PROVIDER = (os.environ.get("EMAIL_PROVIDER") or "resend").strip().lower()

_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "send us your password", "enter your password below", "confirm your card number",
             "your full card number", "seed phrase", "recovery phrase", "verify your card",
             "social security number", "confirm your bank details")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host: str) -> bool:
    if not host or "xn--" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown: str, real: str) -> bool:
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject: str, html: str) -> None:
    scan = _EmailScan()
    scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        host = urlparse(low).hostname or ""
        if not _host_ok(host) or urlparse(low).username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} != real link host {real!r} (G3)")


async def _send_via_resend(to: str, subject: str, html: str, from_name: str | None = None, attachments: list | None = None) -> str | None:
    sender = f"{from_name or EMAIL_FROM_NAME} <{EMAIL_FROM_ADDRESS}>"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{RESEND_BASE_URL}/emails",
            headers={"Authorization": f"Bearer {RESEND_API_KEY}", "Content-Type": "application/json"},
            json={"from": sender, "to": [to], "subject": subject, "html": html, **({"attachments": attachments} if attachments else {})},
        )
    resp.raise_for_status()
    return resp.json().get("id")


async def _send_via_brevo(to: str, subject: str, html: str, from_name: str | None = None, attachments: list | None = None) -> str | None:
    # Transactional only — no contact/list mutation. Sender is the verified CRMEvent mailbox.
    payload = {
        "sender": {"name": from_name or EMAIL_FROM_NAME, "email": EMAIL_FROM_ADDRESS},
        "to": [{"email": to}],
        "subject": subject,
        "htmlContent": html,
    }
    if attachments:
        payload["attachment"] = [{"name": a["filename"], "content": a["content"]} for a in attachments]
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            BREVO_EMAIL_URL,
            headers={"accept": "application/json", "content-type": "application/json", "api-key": BREVO_API_KEY},
            json=payload,
        )
    resp.raise_for_status()  # error body never contains the api-key
    return (resp.json() or {}).get("messageId")


async def _send_via_managed(to: str, subject: str, html: str, from_name: str | None = None, attachments: list | None = None) -> str | None:
    payload = {"to": [to], "subject": subject, "html": html, "from_name": from_name or EMAIL_FROM_NAME}
    if EMAIL_REPLY_TO:
        payload["contact_email"] = EMAIL_REPLY_TO
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"{EMAIL_BASE_URL}/api/v1/email/send",
                                 headers={"X-Email-Key": EMAIL_KEY}, json=payload)
    resp.raise_for_status()
    return resp.json().get("id")


_SENDERS = {"brevo": _send_via_brevo, "resend": _send_via_resend, "managed": _send_via_managed}


def _provider_configured(provider: str) -> bool:
    if provider == "brevo":
        return bool(BREVO_API_KEY and EMAIL_FROM_ADDRESS)
    if provider == "resend":
        return bool(RESEND_API_KEY and EMAIL_FROM_ADDRESS)
    if provider == "managed":
        return bool(EMAIL_KEY)
    return False


def _provider_order() -> list[str]:
    """Ordered providers to try: primary first, then fallbacks (Resend stays available
    as fallback during the migration). Default 'resend' keeps production unchanged."""
    if EMAIL_PROVIDER == "brevo":
        return ["brevo", "resend", "managed"]
    if EMAIL_PROVIDER == "managed":
        return ["managed", "resend"]
    return ["resend", "managed"]


def _mask_email(addr: str) -> str:
    try:
        local, _, dom = (addr or "").partition("@")
        head = local[:2] if len(local) > 2 else local[:1]
        return f"{head}***@{dom}" if dom else "***"
    except Exception:
        return "***"


async def send_email(*, to: str, subject: str, html: str, from_name: str | None = None, attachments: list | None = None) -> str | None:
    """Send a transactional email through the configured provider with fallback.
    Tracking logs record provider, template (inline), timestamp, outcome and error —
    never the API key, the recipient's full address, the full HTML, or invite tokens."""
    _assert_safe_email(subject, html)
    if (to or "").lower().rsplit("@", 1)[-1] in ("example.com", "example.org", "example.net"):  # domini riservati ai test: mai consegnabili
        logger.info("email_skipped reserved_test_domain to=%s subject=%r", _mask_email(to), subject)
        return None
    last_exc = None
    tried = []
    for provider in _provider_order():
        if not _provider_configured(provider):
            continue
        tried.append(provider)
        try:
            message_id = await _SENDERS[provider](to, subject, html, from_name, attachments)
            logger.info("email_sent provider=%s template=inline to=%s subject=%r message_id=%s status=ok",
                        provider, _mask_email(to), subject, message_id)
            return message_id
        except Exception as exc:  # noqa: BLE001 — try the next provider
            last_exc = exc
            detail = getattr(getattr(exc, "response", None), "status_code", type(exc).__name__)
            logger.warning("email_send_failed provider=%s template=inline to=%s subject=%r status=error error=%s",
                           provider, _mask_email(to), subject, detail)
            continue
    if last_exc is not None:
        raise last_exc
    raise RuntimeError(f"Nessun provider email configurato (EMAIL_PROVIDER={EMAIL_PROVIDER}, tentati={tried})")


def _shell(content_html: str, logo_url: str = None, logo_alt: str = "CRMEvent") -> str:
    """Shared base layout for CRMEvent internal/transactional emails: white header with the
    centered official logo, dark text, Tiffany accents, client-compatible (Gmail/Outlook/Apple/mobile)."""
    return (
        '<!--[if mso]><style>body,table,td,a{font-family:Arial,Helvetica,sans-serif !important}</style><![endif]-->'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        'style="background:#f4f6f8;margin:0;padding:24px 12px">'
        '<tr><td align="center">'
        '<table role="presentation" width="560" cellpadding="0" cellspacing="0" border="0" '
        'style="width:560px;max-width:100%;background:#ffffff;border:1px solid #e6eaef;border-radius:14px">'
        '<tr><td align="center" style="background:#ffffff;padding:30px 32px 10px;border-radius:14px 14px 0 0">'
        f'<img src="{logo_url or EMAIL_LOGO_URL}" alt="{escape(logo_alt)}" width="{160 if logo_url else 200}" '
        'style="display:block;width:200px;max-width:62%;height:auto;border:0;margin:0 auto;outline:none;text-decoration:none" /></td></tr>'
        f'<tr><td style="padding:18px 32px 6px;font-family:Arial,Helvetica,sans-serif">{content_html}</td></tr>'
        '<tr><td style="padding:16px 32px 26px;border-top:1px solid #eef1f5;font-family:Arial,Helvetica,sans-serif">'
        '<p style="color:#9aa4b2;font-size:12px;line-height:1.6;margin:0">Inviato da CRMEvent · Non chiediamo mai password o dati di pagamento via email.</p>'
        '</td></tr></table></td></tr></table>'
    )


def _first_name(name: str) -> str:
    """Solo il Nome per il saluto: mai l'email, mai Nome+Cognome. Vuoto se non disponibile."""
    n = (name or "").strip()
    if not n or "@" in n:
        return ""
    return n.split()[0]


def greeting_html(name: str) -> str:
    first = _first_name(name)
    saluto = f"Ciao {escape(first)}," if first else "Ciao,"
    return f'<p style="color:#0f172a;font-size:16px;font-weight:700;margin:0 0 12px">{saluto}</p>'


def greeting_text(name: str) -> str:
    first = _first_name(name)
    return f"Ciao {first}," if first else "Ciao,"


def link_email(*, name: str, intro: str, cta_label: str, url: str, footer_note: str, access_url: str | None = None) -> str:
    safe_url = escape(url)
    content = (
        greeting_html(name) +
        f'<p style="color:#475569;font-size:15px;line-height:1.7;margin:0 0 22px">{escape(intro)}</p>'
        '<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin:8px auto 22px">'
        '<tr><td align="center" bgcolor="#0ABAB5" style="border-radius:8px">'
        f'<a href="{safe_url}" style="display:inline-block;padding:13px 28px;font-family:Arial,Helvetica,sans-serif;'
        f'font-size:15px;font-weight:700;color:#0f172a;text-decoration:none;border-radius:8px">{escape(cta_label)}</a>'
        '</td></tr></table>'
        '<p style="color:#94a3b8;font-size:12px;line-height:1.6;margin:0 0 4px">Se il pulsante non funziona, copia e incolla questo link nel browser:</p>'
        f'<p style="margin:0 0 18px;word-break:break-all"><span style="color:#088F8A;font-size:12px">{safe_url}</span></p>'
        + (f'<p style="color:#334155;font-size:13px;line-height:1.6;margin:0 0 18px;padding:12px 14px;background:#f0fbfa;border-radius:8px;word-break:break-word;overflow-wrap:anywhere">{ACCESS_NOTE} '
           f'<a href="{escape(access_url)}" style="color:#088F8A;font-weight:700;text-decoration:underline">{escape(access_url.split("://", 1)[-1])}</a></p>' if access_url else "") +
        f'<p style="color:#94a3b8;font-size:12px;line-height:1.6;margin:0">{escape(footer_note)}</p>'
    )
    return _shell(content)



FOOTER_LOGO_URL = (os.environ.get("PUBLIC_SITE_URL") or "https://crmevent.it").rstrip("/") + "/logo-crmevent.png"
ACCESS_NOTE = ("Puoi accedere alla tua area personale anche direttamente da CRMEvent, utilizzando la tua email e password. "
               "Aggiungi CRMEvent alla schermata Home del tuo smartphone per accedere rapidamente alle informazioni dei tuoi eventi.")
def _incarichi_html(incs, disp=None) -> str:
    """Riquadro compatto: incarichi (Team · Mansione, turni se assegnati) e disponibilità dichiarate. Niente righe vuote."""
    td = 'style="padding:8px 0;border-top:1px solid #e2e8f0;font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:1.5;color:#0f172a"'
    cap = 'style="font-family:Arial,Helvetica,sans-serif;font-size:12px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.05em;padding:6px 0"'
    rows = ""
    for i in incs or []:
        orari = "<br>".join(f"{'/'.join(reversed(o['data'].split('-')))} · {o['dalle']} – {o['alle']}" for o in i.get("orari") or [])
        label = f'<span style="color:#088F8A;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em">{escape(i["titolo"])}</span><br>' if len(incs) > 1 else ""
        rows += f'<tr><td {td}>{label}<b>{escape(i.get("label") or "")}</b>' + (f'<br><span style="color:#475569;font-size:13px">{orari}</span>' if orari else "") + '</td></tr>'
    if rows:
        rows = f'<tr><td {cap}>{"Incarichi" if len(incs) > 1 else "Incarico"}</td></tr>' + rows
    if disp:
        rows += f'<tr><td {cap}>Disponibilità</td></tr><tr><td {td}>' + "<br>".join(f'{escape(d["giorno"])} – {escape(d["fasce"])}' for d in disp) + '</td></tr>'
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 20px">{rows}</table>' if rows else ""


def _ospitalita_html(osp) -> str:
    """Pernottamento e pasti assegnati alla persona (pasti senza date). Solo ciò che esiste: niente righe vuote."""
    osp = osp or {}
    td = 'style="padding:8px 0;border-top:1px solid #e2e8f0;font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:1.5;color:#0f172a"'
    cap = 'style="font-family:Arial,Helvetica,sans-serif;font-size:12px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.05em;padding:6px 0"'
    sub = 'style="color:#475569;font-size:13px"'
    rows = ""
    for l in osp.get("lodgings") or []:
        date = " · ".join(x for x in (f'Arrivo {l["arrivo"]}' if l.get("arrivo") else "", f'Partenza {l["partenza"]}' if l.get("partenza") else "",
                                      ("1 notte" if l["notti"] == 1 else f'{l["notti"]} notti') if l.get("notti") else "") if x)
        bits = [escape(l["indirizzo"]) if l.get("indirizzo") else "", f'Camera {escape(l["camera"])}' if l.get("camera") else "", date]
        rows += f'<tr><td {td}><b>{escape(l.get("nome") or "Struttura")}</b>' + "".join(f'<br><span {sub}>{b}</span>' for b in bits if b) + '</td></tr>'
    if rows:
        rows = f'<tr><td {cap}>Pernottamento</td></tr>' + rows
    meals = osp.get("meals") or []
    if meals:
        rows += f'<tr><td {cap}>Pasti</td></tr><tr><td {td}>' + "<br>".join(
            f'<b>{escape(m["tipo"])}</b>' + (f' <span {sub}>– {escape(m["luogo"])}</span>' if m.get("luogo") else "") for m in meals) + '</td></tr>'
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 20px">{rows}</table>' if rows else ""


_ACCESS_HINT = ("Al primo accesso, utilizza la tua email e segui le istruzioni per impostare la password. Se hai già attivato il tuo account, utilizza le tue credenziali.\n"
                "Ti consigliamo di aggiungere CRMEvent alla schermata Home del tuo smartphone per accedere rapidamente alla tua area personale.")
STAFF_KINDS = {
    "nuovo": ("La tua partecipazione all'evento", "Accedi alla tua area personale",
              "sei stato registrato come {ruolo} per <b>{evento}</b>. Nella tua area personale trovi tutte le informazioni che ti riguardano.", _ACCESS_HINT),
    "esistente": ("Sei stato associato all'evento", "Accedi alla tua area personale",
                  "sei stato associato a <b>{evento}</b> come {ruolo}. Nella tua area personale trovi questo evento insieme agli altri a cui partecipi.", _ACCESS_HINT),
    "disponibilita": ("Abbiamo ricevuto la tua disponibilità", None,
                      "grazie per aver dato la tua disponibilità per <b>{evento}</b>. Abbiamo ricevuto i tuoi dati e le giornate indicate.",
                      "L'organizzazione ti contatterà per confermare la partecipazione e comunicarti le informazioni operative."),
}


def staff_event_email(*, kind: str, event_name: str, event_date: str, logo_url: str | None, name: str, role: str, cta_url: str | None, access_url: str | None = None, incarichi: list | None = None, disponibilita: list | None = None, ospitalita: dict | None = None):
    """Email Staff/Volontari con l'evento in primo piano. Ritorna (oggetto, html, nome mittente)."""
    subj, cta_label, body, hint = STAFF_KINDS[kind]
    ev = escape(event_name or "Evento")
    ruolo = "Volontario" if role == "volunteer" else "Staff"
    if logo_url:
        head = (f'<img src="{escape(logo_url)}" alt="{ev}" width="180" style="display:block;width:180px;max-width:60%;height:auto;'
                'max-height:120px;border:0;margin:0 auto 14px;outline:none;text-decoration:none" />')
    else:
        initials = escape("".join(w[0] for w in ([x for x in (event_name or "E").split() if len(x) > 2][:2] or ["E"])).upper())
        head = ('<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin:0 auto 14px"><tr>'
                f'<td align="center" bgcolor="#0ABAB5" width="64" height="64" style="width:64px;height:64px;border-radius:32px;color:#ffffff;'
                f'font-size:24px;font-weight:700;font-family:Arial,Helvetica,sans-serif">{initials}</td></tr></table>')
    cta = ""
    if cta_url and cta_label:
        u = escape(cta_url)
        cta = ('<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin:6px auto 20px">'
               '<tr><td align="center" bgcolor="#0ABAB5" style="border-radius:8px">'
               f'<a href="{u}" style="display:inline-block;padding:14px 30px;font-family:Arial,Helvetica,sans-serif;font-size:15px;'
               f'font-weight:700;color:#0f172a;text-decoration:none;border-radius:8px">{escape(cta_label)}</a></td></tr></table>'
               '<p style="color:#94a3b8;font-size:12px;line-height:1.6;margin:0 0 4px">Oppure apri questo indirizzo nel browser:</p>'
               f'<p style="margin:0 0 16px;word-break:break-all;overflow-wrap:anywhere"><span style="color:#088F8A;font-size:12px">{u}</span></p>')
    html = (
        '<!--[if mso]><style>body,table,td,a{font-family:Arial,Helvetica,sans-serif !important}</style><![endif]-->'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#f4f6f8;margin:0;padding:24px 12px">'
        '<tr><td align="center"><!--[if mso]><table role="presentation" width="560" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        'style="width:100%;max-width:560px;background:#ffffff;border:1px solid #e6eaef;border-radius:14px">'
        f'<tr><td align="center" style="padding:32px 28px 18px;border-bottom:4px solid #0ABAB5;font-family:Arial,Helvetica,sans-serif">{head}'
        f'<h1 style="margin:0;color:#0f172a;font-size:22px;line-height:1.3;font-weight:700">{ev}</h1>'
        + (f'<p style="margin:6px 0 0;color:#64748b;font-size:14px">{escape(event_date)}</p>' if event_date else "") +
        '</td></tr>'
        '<tr><td style="padding:24px 32px 8px;font-family:Arial,Helvetica,sans-serif">'
        + greeting_html(name) +
        f'<p style="color:#334155;font-size:15px;line-height:1.7;margin:0 0 20px">{body.format(evento=ev, ruolo=ruolo)}</p>'
        + _incarichi_html(incarichi, disponibilita) + _ospitalita_html(ospitalita) +
        f'{cta}<p style="color:#64748b;font-size:13px;line-height:1.6;margin:0 0 18px">{escape(hint).replace(chr(10), "<br>")}</p>'
        + (f'<p style="color:#334155;font-size:13px;line-height:1.6;margin:0 0 18px;padding:12px 14px;background:#f0fbfa;border-radius:8px;word-break:break-word;overflow-wrap:anywhere">{ACCESS_NOTE} '
           f'<a href="{escape(access_url)}" style="color:#088F8A;font-weight:700;text-decoration:underline">{escape(access_url.split("://", 1)[-1])}</a></p>' if access_url else "") +
        '</td></tr>'
        '<tr><td align="center" style="padding:14px 32px 22px;border-top:1px solid #eef1f5;font-family:Arial,Helvetica,sans-serif">'
        f'<img src="{FOOTER_LOGO_URL}" alt="CRMEvent" width="72" style="display:block;width:72px;height:auto;border:0;margin:0 auto 6px;opacity:0.8" />'
        '<p style="color:#9aa4b2;font-size:11px;line-height:1.6;margin:0">Gestione Staff e Volontari tramite CRMEvent · '
        '<a href="https://crmevent.it" style="color:#9aa4b2;text-decoration:underline">crmevent.it</a></p>'
        '</td></tr></table><!--[if mso]></td></tr></table><![endif]--></td></tr></table>'
    )
    return f"{event_name or 'Evento'} – {subj}", html, re.sub(r'[\\"<>,;:@()\[\]\r\n]+', " ", f"{(event_name or 'Evento')[:60]} | CRMEvent").strip()
