"""CRMEvent Race — prodotti e servizi aggiuntivi (merchandising): catalogo, carrello, ordini, consegne, rimborsi."""
import csv
import io
import re
import uuid
from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

DELIVERY = {"da_consegnare": "Da consegnare", "parziale": "Consegnato parzialmente", "consegnato": "Consegnato", "annullato": "Annullato"}
PAYMENT = {"pagato": "Pagato", "non_dovuto": "Gratuito", "in_attesa": "In attesa", "fallito": "Non riuscito", "rimborsato": "Rimborsato", "rimborsato_parziale": "Rimborsato in parte"}


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class VarianteIn(BaseModel):
    id: Optional[str] = None
    nome: str = Field(min_length=1, max_length=60)
    prezzo: Optional[float] = Field(default=None, ge=0, le=100000)
    disponibilita: Optional[int] = Field(default=None, ge=0, le=1000000)


class ProdottoIn(BaseModel):
    tipo: str = Field(default="prodotto", pattern="^(prodotto|servizio)$")
    nome: str = Field(min_length=1, max_length=120)
    categoria: str = Field(default="", max_length=60)
    descrizione: str = Field(default="", max_length=300)
    immagine_url: Optional[str] = Field(default=None, max_length=600)
    prezzo: float = Field(default=0, ge=0, le=100000)
    iva: Optional[float] = Field(default=None, ge=0, le=100)
    disponibilita: Optional[int] = Field(default=None, ge=0, le=1000000)
    max_per_ordine: Optional[int] = Field(default=None, ge=1, le=1000)
    varianti: List[VarianteIn] = Field(default=[], max_length=40)
    vendita_dal: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    vendita_al: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    percorsi: List[str] = Field(default=[], max_length=50)
    ordine: int = Field(default=0, ge=0, le=9999)
    attivo: bool = True
    ritiro: str = Field(default="", max_length=600)
    per: str = Field(default="ordine", pattern="^(ordine|partecipante)$")


class DeliveryRow(BaseModel):
    id: str
    consegnati: int = Field(ge=0, le=100000)
    prima: int = Field(ge=0, le=100000)


class DeliveryIn(BaseModel):
    righe: List[DeliveryRow] = Field(min_length=1, max_length=200)


class RefundRow(BaseModel):
    id: str
    quantita: int = Field(ge=1, le=100000)


class RefundIn(BaseModel):
    righe: List[RefundRow] = Field(min_length=1, max_length=200)
    ripristina: bool = True
    motivo: str = Field(default="", max_length=300)


class FeeIn(BaseModel):
    percentuale: Optional[float] = Field(default=None, ge=0, le=100)
    fisso: Optional[float] = Field(default=None, ge=0, le=1000)


class FeesIn(BaseModel):
    iscrizioni: FeeIn = FeeIn()
    prodotti: FeeIn = FeeIn()


def delivery_state(lines: list) -> Optional[str]:
    if not lines:
        return None
    act = sum(ln["quantita"] - ln.get("annullati", 0) for ln in lines)
    done = sum(ln.get("consegnati", 0) for ln in lines)
    return "annullato" if act == 0 else "da_consegnare" if done == 0 else "parziale" if done < act else "consegnato"


def build(db, ctx: dict):
    r = APIRouter()
    editor, sa, get_race, release, audit = ctx["editor"], ctx["sa"], ctx["race"], ctx["release"], ctx["audit"]
    PAY = ctx["pay"]
    pay_of = ctx.get("pay_of")

    def price_of(p: dict, v: Optional[dict]) -> float:
        return float(v["prezzo"]) if v and v.get("prezzo") is not None else float(p.get("prezzo") or 0)

    def paid(p: dict) -> bool:
        return float(p.get("prezzo") or 0) > 0 or any(float(v.get("prezzo") or 0) > 0 for v in p.get("varianti") or [])

    def on_sale(p: dict) -> bool:
        t = date.today().isoformat()
        return bool(p.get("attivo")) and (not p.get("vendita_dal") or p["vendita_dal"] <= t) and (not p.get("vendita_al") or t <= p["vendita_al"])

    async def catalog(race_id: str) -> list:
        return await db.race_products.find({"race_id": race_id, "deleted_at": None}, {"_id": 0}).sort([("ordine", 1), ("created_at", 1)]).to_list(500)

    async def used(race_id: str) -> dict:
        out = {}
        async for c in db.race_counters.find({"_id": {"$regex": f"^{re.escape(race_id)}\\|(prod|var)\\|"}}):
            out[c["_id"].split("|", 1)[1]] = max(0, c.get("used", 0))
        return out

    def left(cap: Optional[int], n: int) -> Optional[int]:
        return None if cap is None else max(0, cap - n)

    def stock(p: dict, u: dict) -> dict:
        tot = u.get(f"prod|{p['id']}", 0)
        vs = [{**v, "impegnati": u.get(f"var|{p['id']}|{v['id']}", 0), "residuo": left(v.get("disponibilita"), u.get(f"var|{p['id']}|{v['id']}", 0))} for v in p.get("varianti") or []]
        res = left(p.get("disponibilita"), tot)
        out = res == 0 or (bool(vs) and all(v["residuo"] == 0 for v in vs))
        return {**p, "varianti": vs, "impegnati": tot, "residuo": res, "esaurito": out}

    def buyable(p: dict, v: Optional[dict]) -> Optional[int]:
        """Quantità massima acquistabile ora (None = nessun limite)."""
        caps = [c for c in (p.get("residuo"), (v or {}).get("residuo"), p.get("max_per_ordine")) if c is not None]
        return min(caps) if caps else None

    async def public(x: dict) -> dict:
        u = await used(x["id"]); pay = await pay_of(x["org_id"]) if pay_of else PAY
        items = [stock(p, u) for p in await catalog(x["id"])]
        show = lambda p: {"id": p["id"], "nome": p["nome"], "esaurito": p["esaurito"],
                          "varianti": [{"id": v["id"], "nome": v["nome"], "prezzo": price_of(p, v), "esaurito": v["residuo"] == 0 or p["residuo"] == 0, "max": buyable(p, v)} for v in p["varianti"]]}
        shop = [{**show(p), **{k: p.get(k) for k in ("tipo", "categoria", "descrizione", "immagine_url", "percorsi", "per", "ritiro")}, "prezzo": float(p.get("prezzo") or 0), "max": buyable(p, None)}
                for p in items if on_sale(p) and (pay != "off" or not paid(p))]
        byid = {p["id"]: p for p in items}
        return {"prodotti": shop, "inclusi": {q["id"]: [show(byid[i]) for i in q.get("inclusi") or [] if i in byid] for q in x.get("quote") or []}}

    async def cart(x: dict, body, people: list) -> tuple:
        """Valida il carrello e restituisce (righe, prenotazioni, limiti, etichette)."""
        prods = {p["id"]: p for p in await catalog(x["id"])}
        lines, need, caps, labels, per_prod = [], {}, {}, {}, {}

        def add(p, v, q, idx, incluso):
            price = 0.0 if incluso else price_of(p, v)
            lines.append({"id": uuid.uuid4().hex[:12], "product_id": p["id"], "variante_id": v["id"] if v else None, "nome": p["nome"], "variante": v["nome"] if v else None, "tipo": p["tipo"],
                          "categoria": p.get("categoria") or "", "prezzo": price, "iva": p.get("iva"), "quantita": q, "totale": round(price * q, 2), "incluso": incluso, "reg_index": idx,
                          "ritiro": p.get("ritiro") or "", "consegnati": 0, "annullati": 0})
            k = f"prod|{p['id']}"
            need[k], caps[k], labels[k] = need.get(k, 0) + q, p.get("disponibilita"), p["nome"]
            if v:
                k = f"var|{p['id']}|{v['id']}"
                need[k], caps[k], labels[k] = need.get(k, 0) + q, v.get("disponibilita"), f"{p['nome']} · {v['nome']}"

        def variant(p, vid, who=""):
            vs = p.get("varianti") or []
            v = next((v for v in vs if v["id"] == vid), None)
            if vs and not v:
                raise HTTPException(status_code=422, detail=f"Scegli la variante di «{p['nome']}»" + (f" per {who}" if who else ""))
            return v

        i = 0
        for it in body.items:
            extra = getattr(it, "inclusi", None) or []
            for j, _ in enumerate(it.partecipanti):
                pp = people[i]
                sel = extra[j] if j < len(extra) and isinstance(extra[j], dict) else {}
                for pid in pp["quota"].get("inclusi") or []:
                    p = prods.get(pid)
                    if p:
                        add(p, variant(p, sel.get(pid), f"{pp['dati']['nome']} {pp['dati']['cognome']}"), 1, i, True)
                i += 1
        courses = {pp["percorso"]["id"] for pp in people}
        for c in getattr(body, "prodotti", None) or []:
            p = prods.get(str(c.get("product_id") or ""))
            if not p or not on_sale(p):
                raise HTTPException(status_code=409, detail="Uno dei prodotti scelti non è più disponibile: aggiorna la pagina")
            try:
                q = int(c.get("quantita") or 0)
            except (TypeError, ValueError):
                q = 0
            if q < 1 or q > 1000:
                raise HTTPException(status_code=422, detail=f"«{p['nome']}»: quantità non valida")
            idx = c.get("partecipante")
            if idx is not None and (not isinstance(idx, int) or idx < 0 or idx >= len(people)):
                raise HTTPException(status_code=422, detail=f"«{p['nome']}»: partecipante non valido")
            ok = courses if idx is None else {people[idx]["percorso"]["id"]}
            if p.get("percorsi") and not (set(p["percorsi"]) & ok):
                raise HTTPException(status_code=422, detail=f"«{p['nome']}» non è disponibile per il percorso scelto")
            v = variant(p, c.get("variante_id"))
            per_prod[p["id"]] = per_prod.get(p["id"], 0) + q
            if p.get("max_per_ordine") and per_prod[p["id"]] > p["max_per_ordine"]:
                raise HTTPException(status_code=422, detail=f"«{p['nome']}»: puoi acquistarne al massimo {p['max_per_ordine']} per ordine")
            if (await pay_of(x["org_id"]) if pay_of else PAY) != "simulazione" and price_of(p, v) > 0:
                raise HTTPException(status_code=409, detail="Gli acquisti a pagamento non sono ancora disponibili per questo evento")
            add(p, v, q, idx, False)
        return lines, need, caps, labels

    async def fees() -> dict:
        d = await db.race_settings.find_one({"_id": "fees"}) or {}
        return {k: {"percentuale": (d.get(k) or {}).get("percentuale"), "fisso": (d.get(k) or {}).get("fisso")} for k in ("iscrizioni", "prodotti")}

    async def expected_fees(isc: float, prod: float) -> Optional[dict]:
        """Commissioni previste (solo informative finché i pagamenti reali non sono attivi). Nessuna percentuale nel codice: valori del Super Admin."""
        f = await fees()
        calc = lambda c, amount: None if c["percentuale"] is None and c["fisso"] is None or amount <= 0 else round(amount * (c["percentuale"] or 0) / 100 + (c["fisso"] or 0), 2)
        out = {"iscrizioni": calc(f["iscrizioni"], isc), "prodotti": calc(f["prodotti"], prod)}
        return out if any(v is not None for v in out.values()) else None

    async def copy_catalog(src_id: str, x: dict) -> dict:
        ids = {}
        docs = []
        for p in await catalog(src_id):
            ids[p["id"]] = uuid.uuid4().hex[:12]
            docs.append({**p, "id": ids[p["id"]], "race_id": x["id"], "created_at": _iso(), "updated_at": _iso()})
        if docs:
            await db.race_products.insert_many(docs)
        return ids

    async def ensure_indexes():
        await db.race_products.create_index([("race_id", 1), ("ordine", 1)])
        await db.race_products.create_index("id", unique=True)

    # ---------------- catalogo ----------------
    def _clean(body: ProdottoIn, x: dict, old: Optional[dict] = None) -> dict:
        d = body.model_dump()
        if d["vendita_dal"] and d["vendita_al"] and d["vendita_al"] < d["vendita_dal"]:
            raise HTTPException(status_code=422, detail="La data di fine vendita precede quella di inizio")
        names = [v["nome"].strip().lower() for v in d["varianti"]]
        if len(set(names)) != len(names):
            raise HTTPException(status_code=422, detail="Due varianti hanno lo stesso nome")
        keep = {v["id"] for v in (old or {}).get("varianti") or []}
        for v in d["varianti"]:
            v["nome"] = v["nome"].strip()
            v["id"] = v["id"] if v.get("id") in keep else uuid.uuid4().hex[:8]
        valid = {p["id"] for p in x.get("percorsi") or []}
        d["percorsi"] = [p for p in d["percorsi"] if p in valid]
        for k in ("nome", "categoria", "descrizione", "ritiro"):
            d[k] = d[k].strip()
        return d

    async def _product(user: dict, pid: str) -> dict:
        p = await db.race_products.find_one({"org_id": user["org_id"], "id": pid, "deleted_at": None}, {"_id": 0})
        if not p:
            raise HTTPException(status_code=404, detail="Prodotto non trovato")
        return p

    @r.get("/race/events/{rid}/products")
    async def products(rid: str, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        u = await used(rid)
        return [stock(p, u) for p in await catalog(x["id"])]

    @r.post("/race/events/{rid}/products")
    async def product_create(rid: str, body: ProdottoIn, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        if await db.race_products.count_documents({"race_id": rid, "deleted_at": None}) >= 200:
            raise HTTPException(status_code=409, detail="Hai raggiunto il numero massimo di prodotti per evento")
        p = {**_clean(body, x), "id": uuid.uuid4().hex[:12], "org_id": x["org_id"], "race_id": rid, "created_at": _iso(), "updated_at": _iso()}
        await db.race_products.insert_one({**p})
        await audit(user, "race_product_created", org_id=x["org_id"], detail=p["nome"])
        return stock(p, {})

    @r.put("/race/products/{pid}")
    async def product_update(pid: str, body: ProdottoIn, user: dict = Depends(editor)):
        old = await _product(user, pid)
        x = await get_race(user, old["race_id"])
        d = _clean(body, x, old)
        u = await used(x["id"])
        gone = [v for v in old.get("varianti") or [] if v["id"] not in {n["id"] for n in d["varianti"]} and u.get(f"var|{pid}|{v['id']}", 0) > 0]
        if gone:
            raise HTTPException(status_code=409, detail=f"La variante «{gone[0]['nome']}» è già stata acquistata: non puoi eliminarla. Imposta la disponibilità a 0 per non venderla più")
        if not old.get("varianti") and d["varianti"] and u.get(f"prod|{pid}", 0) > 0:
            raise HTTPException(status_code=409, detail="Questo prodotto è già stato acquistato senza varianti: crea un nuovo prodotto per aggiungerle")
        await db.race_products.update_one({"id": pid}, {"$set": {**d, "updated_at": _iso()}})
        return stock({**old, **d}, u)

    @r.post("/race/products/{pid}/duplicate")
    async def product_duplicate(pid: str, user: dict = Depends(editor)):
        old = await _product(user, pid)
        p = {**old, "id": uuid.uuid4().hex[:12], "nome": f"{old['nome']} (copia)"[:120], "attivo": False, "created_at": _iso(), "updated_at": _iso(),
             "varianti": [{**v, "id": uuid.uuid4().hex[:8]} for v in old.get("varianti") or []]}
        await db.race_products.insert_one({**p})
        return stock(p, {})

    @r.delete("/race/products/{pid}")
    async def product_delete(pid: str, user: dict = Depends(editor)):
        old = await _product(user, pid)
        x = await get_race(user, old["race_id"])
        if await db.race_orders.find_one({"race_id": x["id"], "prodotti.product_id": pid}, {"_id": 1}):
            raise HTTPException(status_code=409, detail="Questo prodotto compare in almeno un ordine: non puoi eliminarlo. Disattivalo per non venderlo più")
        if any(pid in (q.get("inclusi") or []) for q in x.get("quote") or []):
            raise HTTPException(status_code=409, detail="Questo prodotto è incluso in una quota di iscrizione: toglilo dalla quota prima di eliminarlo")
        await db.race_products.update_one({"id": pid}, {"$set": {"deleted_at": _iso(), "deleted_by": user.get("email"), "attivo": False}})  # eliminazione logica
        return {"ok": True}

    # ---------------- ordini, consegne, rimborsi ----------------
    def _view(o: dict, regs: list) -> dict:
        lines = o.get("prodotti") or []
        pay = (o.get("pagamento") or {}).get("stato")
        ref = float((o.get("pagamento") or {}).get("rimborsato") or 0)
        if ref > 0:
            pay = "rimborsato" if ref >= float(o.get("totale") or 0) else "rimborsato_parziale"
        return {"id": o["id"], "numero": o["numero"], "stato": o["stato"], "pagamento": pay, "simulato": bool(o.get("simulato")), "created_at": o.get("created_at"),
                "buyer": {k: (o.get("buyer") or {}).get(k) for k in ("nome", "cognome", "email")}, "totale": o.get("totale"),
                "totale_prodotti": round(sum((ln["quantita"] - ln.get("annullati", 0)) * ln["prezzo"] for ln in lines), 2), "rimborsato": ref,
                "consegna": delivery_state(lines), "prodotti": lines,
                "partecipanti": [{k: g.get(k) for k in ("id", "nome", "cognome", "numero", "pettorale", "percorso", "stato")} for g in regs]}

    async def _orders(rid: str, q: Optional[str], only_products: bool, stati: list) -> list:
        f = {"race_id": rid, "stato": {"$in": stati}}
        if only_products:
            f["prodotti.0"] = {"$exists": True}
        q = (q or "").strip()[:200]
        if q:
            m = re.search(r"/iscrizioni/ordine/([\w-]{16,})", q)
            if m:
                f["token"] = m.group(1)
            else:
                rx = {"$regex": re.escape(q), "$options": "i"}
                parts = [re.escape(w) for w in q.split() if w]
                both = [{"nome": {"$regex": parts[0], "$options": "i"}, "cognome": {"$regex": parts[-1], "$options": "i"}}, {"cognome": {"$regex": parts[0], "$options": "i"}, "nome": {"$regex": parts[-1], "$options": "i"}}] if len(parts) > 1 else []
                rf = {"race_id": rid, "$or": [{"nome": rx}, {"cognome": rx}, {"numero": q}, {"ordine": rx}, *both, *([{"pettorale": int(q)}] if q.isdigit() else [])]}
                oids = await db.race_registrations.distinct("order_id", rf)
                f["$or"] = [{"id": {"$in": oids}}, {"numero": rx}, {"buyer.cognome": rx}, {"buyer.nome": rx}, {"buyer.email": rx}]
        orders = await db.race_orders.find(f, {"_id": 0}).sort("created_at", -1).to_list(300)
        regs = {}
        async for g in db.race_registrations.find({"order_id": {"$in": [o["id"] for o in orders]}}, {"_id": 0}):
            regs.setdefault(g["order_id"], []).append(g)
        return [_view(o, regs.get(o["id"], [])) for o in orders]

    @r.get("/race/events/{rid}/shop/orders")
    async def shop_orders(rid: str, q: Optional[str] = None, consegna: Optional[str] = None, ritiro: bool = False, user: dict = Depends(editor)):
        await get_race(user, rid)
        rows = await _orders(rid, q, not ritiro, ["confermato"] if ritiro else ["confermato", "in_attesa"])
        if ritiro and not (q or "").strip():
            return []
        return [o for o in rows if not consegna or o["consegna"] == consegna]

    async def _order(user: dict, oid: str) -> dict:
        o = await db.race_orders.find_one({"org_id": user["org_id"], "id": oid}, {"_id": 0})
        if not o:
            raise HTTPException(status_code=404, detail="Ordine non trovato")
        return o

    @r.post("/race/shop/orders/{oid}/delivery")
    async def delivery(oid: str, body: DeliveryIn, user: dict = Depends(editor)):
        o = await _order(user, oid)
        if o["stato"] != "confermato":
            raise HTTPException(status_code=409, detail="Si possono consegnare solo i prodotti di un ordine confermato")
        lines = {ln["id"]: ln for ln in o.get("prodotti") or []}
        for row in body.righe:
            ln = lines.get(row.id)
            if not ln:
                raise HTTPException(status_code=404, detail="Prodotto non trovato nell'ordine")
            if row.consegnati > ln["quantita"] - ln.get("annullati", 0):
                raise HTTPException(status_code=422, detail=f"«{ln['nome']}»: non puoi consegnare più pezzi di quelli acquistati")
        changed = 0
        for row in body.righe:
            ln = lines[row.id]
            if row.consegnati == row.prima:
                continue
            res = await db.race_orders.update_one({"id": oid, "prodotti": {"$elemMatch": {"id": row.id, "consegnati": row.prima}}},
                                                  {"$set": {"prodotti.$.consegnati": row.consegnati, "prodotti.$.consegnato_at": _iso(), "prodotti.$.consegnato_da": user.get("email")}})
            if not res.modified_count:
                raise HTTPException(status_code=409, detail=f"«{ln['nome']}» risulta già aggiornato da un altro operatore: ricarica l'ordine prima di confermare")
            changed += 1
            await db.race_orders.update_one({"id": oid}, {"$push": {"storico": {"at": _iso(), "da": user.get("email"), "azione": f"Consegna {ln['nome']}{' · ' + ln['variante'] if ln.get('variante') else ''}: {row.prima} → {row.consegnati} di {ln['quantita'] - ln.get('annullati', 0)}"}}})
        o = await _order(user, oid)
        return {**_view(o, await db.race_registrations.find({"order_id": oid}, {"_id": 0}).to_list(500)), "modificati": changed}

    @r.post("/race/shop/orders/{oid}/refund")
    async def refund(oid: str, body: RefundIn, user: dict = Depends(editor)):
        o = await _order(user, oid)
        if o["stato"] != "confermato":
            raise HTTPException(status_code=409, detail="Si possono annullare o rimborsare solo i prodotti di un ordine confermato")
        lines = {ln["id"]: ln for ln in o.get("prodotti") or []}
        amount, done = 0.0, []
        for row in body.righe:
            ln = lines.get(row.id)
            if not ln:
                raise HTTPException(status_code=404, detail="Prodotto non trovato nell'ordine")
            if row.quantita > ln["quantita"] - ln.get("annullati", 0) - ln.get("consegnati", 0):
                raise HTTPException(status_code=409, detail=f"«{ln['nome']}»: puoi annullare solo i pezzi non ancora consegnati. Se serve, annulla prima la consegna")
        for row in body.righe:
            ln = lines[row.id]
            res = await db.race_orders.update_one({"id": oid, "prodotti": {"$elemMatch": {"id": row.id, "annullati": ln.get("annullati", 0)}}}, {"$inc": {"prodotti.$.annullati": row.quantita}})
            if not res.modified_count:
                raise HTTPException(status_code=409, detail="L'ordine è stato modificato da un altro operatore: ricaricalo e riprova")
            amount += ln["prezzo"] * row.quantita
            done.append({"id": ln["id"], "nome": ln["nome"], "variante": ln.get("variante"), "quantita": row.quantita, "importo": round(ln["prezzo"] * row.quantita, 2)})
            if body.ripristina:
                keys = [f"prod|{ln['product_id']}"] + ([f"var|{ln['product_id']}|{ln['variante_id']}"] if ln.get("variante_id") else [])
                for k in keys:
                    await release(f"{o['race_id']}|{k}", row.quantita)
                await db.race_orders.update_one({"id": oid}, {"$inc": {f"riserve.{k}": -row.quantita for k in keys}})
        amount = round(amount, 2)
        # Rimborso reale: verrà eseguito sul conto Stripe collegato quando Stripe Connect sarà attivo. Oggi viene solo registrato.
        rec = {"id": uuid.uuid4().hex[:10], "at": _iso(), "da": user.get("email"), "importo": amount, "righe": done, "ripristino": body.ripristina, "motivo": body.motivo.strip(),
               "esecuzione": "non_dovuto" if amount == 0 else "simulato" if o.get("simulato") else "da_eseguire", "provider": None, "provider_ref": None}
        await db.race_orders.update_one({"id": oid}, {"$push": {"rimborsi": rec, "storico": {"at": _iso(), "da": user.get("email"), "azione": f"Annullati prodotti per {amount:.2f} €" + (" con ripristino della disponibilità" if body.ripristina else "")}},
                                                      "$inc": {"pagamento.rimborsato": amount}})
        await audit(user, "race_shop_refund", org_id=o["org_id"], detail=f"{o['numero']} · {amount:.2f} €")
        o = await _order(user, oid)
        return _view(o, await db.race_registrations.find({"order_id": oid}, {"_id": 0}).to_list(500))

    # ---------------- riepilogo ed esportazione ----------------
    async def _summary(x: dict) -> dict:
        u = await used(x["id"])
        cat = [stock(p, u) for p in await catalog(x["id"])]
        rows = {}
        tot = {"venduti": 0, "incasso_prodotti": 0.0, "incasso_servizi": 0.0, "consegnati": 0, "da_consegnare": 0, "in_attesa": 0}
        async for o in db.race_orders.find({"race_id": x["id"], "stato": {"$in": ["confermato", "in_attesa"]}, "prodotti.0": {"$exists": True}}, {"_id": 0, "prodotti": 1, "stato": 1}):
            for ln in o["prodotti"]:
                n = ln["quantita"] - ln.get("annullati", 0)
                if o["stato"] != "confermato":
                    tot["in_attesa"] += n
                    continue
                k = (ln["product_id"], ln.get("variante_id"))
                d = rows.setdefault(k, {"product_id": k[0], "variante_id": k[1], "nome": ln["nome"], "variante": ln.get("variante"), "tipo": ln["tipo"], "venduti": 0, "inclusi": 0, "consegnati": 0, "incasso": 0.0})
                d["venduti"] += n
                d["inclusi"] += n if ln.get("incluso") else 0
                d["consegnati"] += ln.get("consegnati", 0)
                d["incasso"] = round(d["incasso"] + n * ln["prezzo"], 2)
                tot["venduti"] += n
                tot["consegnati"] += ln.get("consegnati", 0)
                tot["incasso_servizi" if ln["tipo"] == "servizio" else "incasso_prodotti"] += n * ln["prezzo"]
        tot["da_consegnare"] = tot["venduti"] - tot["consegnati"]
        tot["incasso_prodotti"], tot["incasso_servizi"] = round(tot["incasso_prodotti"], 2), round(tot["incasso_servizi"], 2)
        res = {}
        for p in cat:
            res[(p["id"], None)] = p["residuo"]
            for v in p["varianti"]:
                res[(p["id"], v["id"])] = v["residuo"] if p["residuo"] is None or v["residuo"] is None else min(v["residuo"], p["residuo"]) if v["residuo"] is not None else p["residuo"]
        out = sorted(({**d, "da_consegnare": d["venduti"] - d["consegnati"], "residuo": res.get((d["product_id"], d["variante_id"]))} for d in rows.values()), key=lambda d: (d["nome"].lower(), d["variante"] or ""))
        return {"totali": tot, "vendite": out, "esauriti": [p["nome"] for p in cat if p["esaurito"]],
                "residui": [{"nome": p["nome"], "residuo": p["residuo"], "varianti": [{"nome": v["nome"], "residuo": v["residuo"]} for v in p["varianti"]]} for p in cat if p["attivo"]]}

    @r.get("/race/events/{rid}/shop/summary")
    async def shop_summary(rid: str, user: dict = Depends(editor)):
        return await _summary(await get_race(user, rid))

    @r.get("/race/events/{rid}/shop/export")
    async def shop_export(rid: str, tipo: str = "ordini", formato: str = "xlsx", user: dict = Depends(editor)):
        x = await get_race(user, rid)
        if tipo == "quantita":
            head = ["Prodotto", "Variante", "Tipo", "Venduti", "di cui inclusi nella quota", "Consegnati", "Da consegnare", "Disponibilità residua", "Incasso"]
            data = [[d["nome"], d["variante"] or "", "Servizio" if d["tipo"] == "servizio" else "Prodotto", d["venduti"], d["inclusi"], d["consegnati"], d["da_consegnare"],
                     "" if d["residuo"] is None else d["residuo"], d["incasso"]] for d in (await _summary(x))["vendite"]]
        else:
            head = ["Numero ordine", "Acquirente", "Email", "Partecipante", "Pettorale", "Codice iscrizione", "Prodotto", "Variante", "Tipo", "Quantità", "Prezzo", "Importo", "IVA %",
                    "Incluso nella quota", "Stato pagamento", "Stato consegna", "Consegnati", "Annullati"]
            data = []
            for o in await _orders(rid, None, True, ["confermato", "in_attesa"]):
                regs = {g["id"]: g for g in o["partecipanti"]}
                for ln in o["prodotti"]:
                    g = regs.get(ln.get("reg_id")) or {}
                    data.append([o["numero"], f"{o['buyer']['nome']} {o['buyer']['cognome']}", o["buyer"]["email"], f"{g['nome']} {g['cognome']}" if g else "", g.get("pettorale") if g.get("pettorale") is not None else "", g.get("numero") or "",
                                 ln["nome"], ln.get("variante") or "", "Servizio" if ln["tipo"] == "servizio" else "Prodotto", ln["quantita"], ln["prezzo"], round((ln["quantita"] - ln.get("annullati", 0)) * ln["prezzo"], 2),
                                 "" if ln.get("iva") is None else ln["iva"], "Sì" if ln.get("incluso") else "No", PAYMENT.get(o["pagamento"], o["pagamento"]),
                                 DELIVERY.get(delivery_state([ln])), ln.get("consegnati", 0), ln.get("annullati", 0)])
        name = f"{'quantita' if tipo == 'quantita' else 'ordini'}-prodotti-{x['slug']}"
        if formato == "csv":
            buf = io.StringIO()
            w = csv.writer(buf, delimiter=";")
            w.writerow(head)
            w.writerows(data)
            return Response(content=("\ufeff" + buf.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
        from openpyxl import Workbook
        wb = Workbook(write_only=True)
        ws = wb.create_sheet("Prodotti")
        ws.append(head)
        for row in data:
            ws.append(row)
        out = io.BytesIO()
        wb.save(out)
        return Response(content=out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'})

    # ---------------- commissioni (Super Admin) ----------------
    @r.get("/platform/race/fees")
    async def fees_get(admin: dict = Depends(sa)):
        return await fees()

    @r.put("/platform/race/fees")
    async def fees_put(body: FeesIn, admin: dict = Depends(sa)):
        await db.race_settings.update_one({"_id": "fees"}, {"$set": {**body.model_dump(), "updated_at": _iso(), "updated_by": admin.get("email")}}, upsert=True)
        await audit(admin, "race_fees_updated", detail="Commissioni CRMEvent Race aggiornate")
        return await fees()

    return {"router": r, "public": public, "cart": cart, "copy_catalog": copy_catalog, "catalog": catalog, "expected_fees": expected_fees, "ensure_indexes": ensure_indexes}
