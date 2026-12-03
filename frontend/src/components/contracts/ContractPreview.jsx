const CLS = {
  h1: "text-center font-display text-lg sm:text-xl font-bold text-slate-900",
  h2: "text-center text-sm text-slate-500 mb-4",
  art: "mt-6 mb-2 font-bold text-slate-900",
  sec: "mt-8 mb-3 pt-6 border-t border-slate-200 text-center font-bold text-tiffany-fg",
  p: "mb-2 text-slate-700 leading-relaxed",
  let: "mb-1.5 pl-5 -indent-5 text-slate-700 leading-relaxed",
};

export function ContractPreview({ blocks, watermark }) {
  return (
    <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-white" data-testid="contract-preview">
      {watermark && (
        <div aria-hidden className="pointer-events-none absolute inset-0 z-10 flex flex-col items-center justify-around overflow-hidden select-none" data-testid="contract-watermark">
          {[0, 1, 2, 3, 4, 5].map((i) => <span key={i} className="-rotate-45 text-[5rem] sm:text-[9rem] font-black tracking-widest text-slate-400/20">BOZZA</span>)}
        </div>
      )}
      <div className="max-h-[70vh] overflow-y-auto px-4 py-6 sm:px-10 sm:py-8 text-sm">
        {blocks.map((b, i) => {
          if (b.t === "li") return <div key={i} className="mb-1 flex gap-2 pl-2 text-slate-700 leading-relaxed"><span className="text-tiffany-fg">•</span><span>{b.text}</span></div>;
          if (b.t === "kv") return <p key={i} className="mb-1 text-slate-700 break-words"><b className="font-semibold text-slate-900">{b.k}:</b> {b.v}</p>;
          return <p key={i} className={CLS[b.t] || CLS.p}>{b.text}</p>;
        })}
      </div>
    </div>
  );
}
