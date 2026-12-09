import { useEffect, useState } from "react";
import api from "@/lib/api";

let cache = {};
const KEY = "crm_area";
const EVT = "crm-area";
export const isPersonal = () => sessionStorage.getItem(KEY) === "personale";
export const setArea = (personal) => {
  if (personal) sessionStorage.setItem(KEY, "personale"); else sessionStorage.removeItem(KEY);
  window.dispatchEvent(new Event(EVT));
};

// Modalità corrente (predefinita: Area gestionale) e disponibilità dell'Area personale per l'account.
export function useArea(user) {
  const [personal, setP] = useState(isPersonal());
  const [available, setA] = useState(null);
  const uid = user?.user_id;
  const org = localStorage.getItem("acting_org_id") || "";
  const key = `${uid}:${org}`;
  useEffect(() => {
    const h = () => setP(isPersonal());
    window.addEventListener(EVT, h);
    return () => window.removeEventListener(EVT, h);
  }, []);
  useEffect(() => {
    if (!uid) return;
    if (!personal && cache.key === key && Date.now() - cache.at < 60000) { setA(cache.val); return; }
    api.get("/me/area").then(({ data }) => { cache = { key, val: !!data.personale, at: Date.now() }; setA(!!data.personale); if (!data.personale) setArea(false); }).catch(() => setA(false));
  }, [uid, personal, key]); // eslint-disable-line react-hooks/exhaustive-deps
  return { personal, available };
}
