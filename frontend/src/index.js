import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "@/index.css";
import "@/app-typography.css";
import App from "@/App";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      refetchOnWindowFocus: false,
    },
  },
});

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </React.StrictMode>,
);

// PWA / schermata Home: nessuna cache offline. Se l'app resta aperta a lungo in background, al rientro
// controlla se è stata pubblicata una nuova versione e la carica (senza reinstallare l'icona).
const mainJs = Array.from(document.scripts).map((x) => x.src).find((x) => /\/static\/js\/main\.[a-z0-9]+\.js/.test(x));
let hiddenAt = 0;
document.addEventListener("visibilitychange", async () => {
  if (document.visibilityState !== "visible") { hiddenAt = Date.now(); return; }
  if (!mainJs || !hiddenAt || Date.now() - hiddenAt < 30 * 60 * 1000) return;
  try {
    const html = await (await fetch(`/index.html?t=${Date.now()}`, { cache: "no-store" })).text();
    const m = html.match(/\/static\/js\/main\.[a-z0-9]+\.js/);
    if (m && !mainJs.endsWith(m[0]) && sessionStorage.getItem("app_reloaded_for") !== m[0]) {
      sessionStorage.setItem("app_reloaded_for", m[0]);
      window.location.reload();
    }
  } catch { /* offline: riprova al prossimo rientro */ }
});
