import { useEffect, useRef, useState } from "react";

// Barra orizzontale comune: resta sul bordo inferiore dello schermo finché il fondo di una tabella (.table-scroll) è fuori vista.
export function TableScrollProxy() {
  const bar = useRef(null);
  const target = useRef(null);
  const [box, setBox] = useState(null);
  useEffect(() => {
    const find = (ev) => {
      if (ev && ev.target === bar.current) return;
      const vh = window.innerHeight;
      const el = window.innerWidth < 768 ? null : [...document.querySelectorAll(".table-scroll")].find((e) => {
        if (e.scrollWidth <= e.clientWidth + 1 || e.closest('[role="dialog"]')) return false;
        const r = e.getBoundingClientRect();
        return r.width > 0 && r.top < vh - 80 && r.bottom > vh + 4;
      });
      target.current = el || null;
      if (!el) return setBox((b) => (b ? null : b));
      const r = el.getBoundingClientRect();
      setBox((b) => (b && b.left === r.left && b.width === r.width && b.inner === el.scrollWidth ? b : { left: r.left, width: r.width, inner: el.scrollWidth }));
      if (bar.current && Math.abs(bar.current.scrollLeft - el.scrollLeft) > 1) bar.current.scrollLeft = el.scrollLeft;
    };
    find();
    document.addEventListener("scroll", find, true);
    window.addEventListener("resize", find);
    const t = setInterval(find, 600);
    return () => { document.removeEventListener("scroll", find, true); window.removeEventListener("resize", find); clearInterval(t); };
  }, []);
  if (!box) return null;
  return (
    <div ref={bar} onScroll={(e) => { if (target.current && Math.abs(target.current.scrollLeft - e.currentTarget.scrollLeft) > 1) target.current.scrollLeft = e.currentTarget.scrollLeft; }}
      className="fixed bottom-0 z-40 overflow-x-auto overflow-y-hidden border-t border-slate-200 bg-white/95" style={{ left: box.left, width: box.width, height: 16 }} data-testid="table-scroll-proxy" aria-hidden="true">
      <div style={{ width: box.inner, height: 1 }} />
    </div>
  );
}
