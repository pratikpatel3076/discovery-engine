const { useCallback, useEffect, useState } = React;

const API_BASE =
  location.protocol === "http:" || location.protocol === "https:"
    ? location.origin
    : "http://localhost:8000";

const CATEGORY_COLORS = {
  Tops: "bg-blue-600",
  Bottoms: "bg-indigo-600",
  Footwear: "bg-amber-600",
  Accessories: "bg-pink-600",
  Outerwear: "bg-slate-600",
  Dresses: "bg-fuchsia-600",
  Bags: "bg-yellow-600",
  Sportswear: "bg-emerald-600",
  Home: "bg-teal-600",
  Electronics: "bg-cyan-600",
};

const INTENT_BARS = [
  { key: "urgent", label: "Urgent", color: "bg-red-500" },
  { key: "browse", label: "Browse", color: "bg-blue-500" },
  { key: "match", label: "Match", color: "bg-purple-500" },
  { key: "bargain", label: "Bargain", color: "bg-green-500" },
];

const DEFAULT_INTENT = { urgent: 0.25, browse: 0.25, match: 0.25, bargain: 0.25 };

const TABS = [
  { id: "home_feed", label: "Home Feed" },
  { id: "search", label: "Search" },
  { id: "complete_look", label: "Complete the Look" },
];

function generateSessionId() {
  if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
  return "sess-" + Math.random().toString(36).slice(2) + Date.now().toString(36);
}

async function api(path, options = {}) {
  const config = {
    method: options.method || "GET",
    headers: { "Content-Type": "application/json" },
  };
  if (options.body !== undefined) config.body = JSON.stringify(options.body);
  const res = await fetch(API_BASE + path, config);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const payload = await res.json();
      if (payload && payload.detail) detail = payload.detail;
    } catch (err) {}
    throw new Error(detail);
  }
  return res.json();
}

function formatINR(value) {
  return (
    "₹" +
    Number(value).toLocaleString("en-IN", { maximumFractionDigits: 0 })
  );
}

function shortTime(iso) {
  try {
    return new Date(iso).toLocaleTimeString();
  } catch (err) {
    return iso;
  }
}

function Panel({ title, children, className = "" }) {
  return (
    <section
      className={
        "bg-[#1e293b] rounded-xl border border-slate-700/60 p-4 space-y-3 " +
        className
      }
    >
      <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
        {title}
      </h2>
      {children}
    </section>
  );
}

function IntentBars({ intent }) {
  return (
    <div className="space-y-3">
      {INTENT_BARS.map(({ key, label, color }) => {
        const value = Math.max(0, Math.min(1, intent[key] ?? 0));
        return (
          <div key={key}>
            <div className="flex justify-between text-xs text-slate-400 mb-1">
              <span>{label}</span>
              <span className="font-mono">{(value * 100).toFixed(0)}%</span>
            </div>
            <div className="h-2.5 bg-slate-700 rounded-full overflow-hidden">
              <div
                className={`h-full ${color} rounded-full transition-all duration-500`}
                style={{ width: (value * 100).toFixed(1) + "%" }}
              ></div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function ColdStartPanel({ coldStart, clickCount }) {
  const remaining = Math.max(0, 3 - clickCount);
  return (
    <Panel title="Personalization State">
      <div className="flex items-center gap-2">
        {coldStart ? (
          <span className="px-3 py-1 rounded-full bg-orange-500/20 text-orange-400 border border-orange-500/40 text-xs font-bold tracking-wide">
            COLD START
          </span>
        ) : (
          <span className="px-3 py-1 rounded-full bg-green-500/20 text-green-400 border border-green-500/40 text-xs font-bold tracking-wide">
            PERSONALIZED
          </span>
        )}
      </div>
      <p className="text-xs text-slate-400">
        {remaining > 0
          ? `${remaining} more click${remaining === 1 ? "" : "s"} to personalize`
          : "Session personalization is active"}
      </p>
      <div className="flex gap-1.5">
        {[0, 1, 2].map((i) => (
          <div
            key={i}
            className={`h-1.5 flex-1 rounded-full transition-all duration-500 ${
              i < clickCount ? "bg-green-400" : "bg-slate-700"
            }`}
          ></div>
        ))}
      </div>
    </Panel>
  );
}

function ProductCard({ product, onClick }) {
  return (
    <div
      onClick={() => onClick(product)}
      className="card-enter relative bg-[#1e293b] rounded-xl overflow-hidden cursor-pointer border border-slate-700/60 hover:border-cyan-500 hover:-translate-y-0.5 transition-all duration-200"
    >
      <div className="relative">
        <img
          src={product.image_url}
          alt={product.title}
          loading="lazy"
          className="w-full h-[270px] object-cover bg-slate-800"
        />
        {product.diversity_reranked && (
          <span
            title="Diversity reranked"
            className="absolute top-2 right-2 w-6 h-6 flex items-center justify-center rounded-full bg-purple-600 text-white text-[11px] font-bold shadow-lg"
          >
            D
          </span>
        )}
      </div>
      <div className="p-3 space-y-2">
        <h3 className="text-sm font-medium leading-snug line-clamp-2 h-10">
          {product.title}
        </h3>
        <div className="flex items-center justify-between gap-2">
          <span
            className={`text-[10px] px-2 py-0.5 rounded-full ${
              CATEGORY_COLORS[product.category] || "bg-slate-600"
            } text-white font-medium`}
          >
            {product.category}
          </span>
          <span className="text-sm font-semibold text-emerald-400 whitespace-nowrap">
            {formatINR(product.price)}
          </span>
        </div>
      </div>
    </div>
  );
}

function Spinner() {
  return (
    <div className="flex flex-col items-center justify-center py-20 gap-3 text-slate-400">
      <div className="w-10 h-10 border-4 border-slate-700 border-t-cyan-400 rounded-full animate-spin"></div>
      <p className="text-xs">Fetching recommendations…</p>
    </div>
  );
}

function LatencyMonitor({ latencyMs }) {
  const tone =
    latencyMs < 50
      ? "text-green-400"
      : latencyMs <= 80
      ? "text-yellow-400"
      : "text-red-400";
  return (
    <Panel title="Latency Monitor">
      <div className={`text-3xl font-bold ${tone}`}>
        {latencyMs.toFixed(1)}
        <span className="text-sm ml-1">ms</span>
      </div>
      {latencyMs > 80 && (
        <p className="text-xs text-red-400 font-semibold">
          ⚠ Latency Warning (&gt; 80ms)
        </p>
      )}
      <div className="text-[11px] text-slate-500">
        green &lt; 50 · yellow 50–80 · red &gt; 80
      </div>
    </Panel>
  );
}

function ReasonCodesPanel({ codes }) {
  return (
    <Panel title="Reason Codes">
      <div className="flex flex-wrap gap-1.5">
        {codes && codes.length > 0 ? (
          codes.map((code) => (
            <span
              key={code}
              className="px-2 py-0.5 rounded-full bg-slate-700/80 text-slate-200 text-[11px] font-mono break-all"
            >
              {code}
            </span>
          ))
        ) : (
          <span className="text-xs text-slate-500">No codes yet</span>
        )}
      </div>
    </Panel>
  );
}

function AuditPreview() {
  const [entries, setEntries] = useState([]);
  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const data = await api("/audit-log?limit=50");
        if (alive) setEntries((data || []).slice(-5).reverse());
      } catch (err) {}
    };
    load();
    const timer = setInterval(load, 10000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);
  return (
    <Panel title="Audit Log Preview">
      {entries.length === 0 ? (
        <p className="text-xs text-slate-500">No audit entries yet</p>
      ) : (
        <ul className="space-y-2">
          {entries.map((entry, idx) => (
            <li
              key={entry.timestamp + "-" + idx}
              className="rounded-lg bg-slate-900/70 border border-slate-700/60 px-2.5 py-2 text-[11px] space-y-1"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-slate-400">
                  {shortTime(entry.timestamp)}
                </span>
                {entry.consent_granted ? (
                  <span className="text-green-400 font-semibold">✓ consent</span>
                ) : (
                  <span className="text-orange-400 font-semibold">✗ no consent</span>
                )}
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-cyan-300 truncate">
                  {entry.model_used}
                </span>
                <span className="font-mono text-slate-400 whitespace-nowrap">
                  {(entry.latency_ms || 0).toFixed(1)}ms
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function StatsPanel({ recCount, currentModel }) {
  return (
    <Panel title="Stats">
      <div className="grid grid-cols-2 gap-2 text-center">
        <div className="rounded-lg bg-slate-900/70 border border-slate-700/60 px-2 py-2">
          <div className="text-xl font-bold text-cyan-300">{recCount}</div>
          <div className="text-[10px] uppercase tracking-wide text-slate-500">
            Recs served
          </div>
        </div>
        <div className="rounded-lg bg-slate-900/70 border border-slate-700/60 px-2 py-2">
          <div className="text-xl font-bold text-purple-300">DPDP</div>
          <div className="text-[10px] uppercase tracking-wide text-slate-500">
            Audit on
          </div>
        </div>
      </div>
      <div className="text-xs text-slate-400 truncate">
        Model:{" "}
        <span className="font-mono text-slate-200">{currentModel}</span>
      </div>
    </Panel>
  );
}

function App() {
  const [sessionId] = useState(generateSessionId);
  const [userIdInput, setUserIdInput] = useState("");
  const [userId, setUserId] = useState("");
  const [consent, setConsent] = useState(false);
  const [clickCount, setClickCount] = useState(0);
  const [intent, setIntent] = useState(DEFAULT_INTENT);
  const [recs, setRecs] = useState([]);
  const [meta, setMeta] = useState({
    cold_start: true,
    latency_ms: 0,
    reason_codes: [],
  });
  const [tab, setTab] = useState("home_feed");
  const [searchInput, setSearchInput] = useState("");
  const [ctlInput, setCtlInput] = useState("");
  const [activeParams, setActiveParams] = useState({ context: "home_feed" });
  const [anchorTitle, setAnchorTitle] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [recCount, setRecCount] = useState(0);

  const applySession = (session) => {
    if (!session) return;
    setClickCount((session.click_history || []).length);
    if (session.intent_vector) setIntent(session.intent_vector);
  };

  const runRecommend = useCallback(
    async (params) => {
      setLoading(true);
      setError(null);
      try {
        const body = {
          session_id: sessionId,
          user_id: userId || null,
          context: params.context,
          top_k: 10,
        };
        if (params.query) body.query = params.query;
        if (params.product_id) body.product_id = params.product_id;
        const data = await api("/recommend", { method: "POST", body });
        setRecs(data.recommendations || []);
        setMeta(data);
        setIntent(data.intent_detected || DEFAULT_INTENT);
        setActiveParams(params);
        setRecCount((c) => c + 1);
      } catch (err) {
        setError(err.message || String(err));
      } finally {
        setLoading(false);
      }
    },
    [sessionId, userId]
  );

  useEffect(() => {
    runRecommend({ context: "home_feed" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const switchTab = (nextTab) => {
    setTab(nextTab);
    setError(null);
    if (nextTab === "home_feed") {
      setAnchorTitle(null);
      runRecommend({ context: "home_feed" });
    } else {
      setRecs([]);
      setLoading(false);
    }
  };

  const handleConsent = async (granted) => {
    setConsent(granted);
    try {
      const session = await api(`/session/${sessionId}/consent`, {
        method: "POST",
        body: { granted },
      });
      applySession(session);
    } catch (err) {
      setError(err.message || String(err));
    }
    runRecommend(activeParams);
  };

  const handleUserIdBlur = () => {
    const trimmed = userIdInput.trim();
    if (trimmed !== userId) setUserId(trimmed);
  };

  const handleCardClick = async (product) => {
    try {
      const session = await api(`/session/${sessionId}/click`, {
        method: "POST",
        body: { product_id: product.product_id },
      });
      applySession(session);
    } catch (err) {
      setError(err.message || String(err));
      return;
    }
    runRecommend(activeParams);
  };

  const handleSearchSubmit = (event) => {
    event.preventDefault();
    const query = searchInput.trim();
    if (!query) return;
    runRecommend({ context: "search", query });
  };

  const handleCtlSubmit = async (event) => {
    event.preventDefault();
    const productId = ctlInput.trim();
    if (!productId) return;
    setAnchorTitle(null);
    setError(null);
    try {
      const product = await api(`/products/${encodeURIComponent(productId)}`);
      setAnchorTitle(product.title);
    } catch (err) {
      setError(`Product "${productId}" not found`);
      return;
    }
    runRecommend({ context: "complete_look", product_id: productId });
  };

  const reasonCodes = meta.reason_codes || [];
  const modelCode = reasonCodes.find((c) => c.startsWith("model:"));
  const currentModel = modelCode ? modelCode.slice(6) : "—";

  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-slate-800 px-4 py-3 flex items-center justify-between">
        <div className="flex items-baseline gap-3">
          <h1 className="text-lg font-bold tracking-tight">
            Discovery<span className="text-cyan-400">Engine</span>
          </h1>
          <span className="hidden sm:inline text-xs text-slate-500">
            Personalized Recommendations · DPDP-compliant inference logging
          </span>
        </div>
        <span className="text-[11px] font-mono text-slate-500 hidden md:block">
          all-MiniLM-L6-v2 · FastAPI
        </span>
      </header>

      <div className="flex-1 flex flex-col lg:flex-row gap-4 p-4">
        <aside className="lg:w-1/4 min-w-0 space-y-4 order-2 lg:order-1">
          <Panel title="Session Info">
            <div className="space-y-2 text-xs">
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Session ID</span>
                <span
                  className="font-mono text-slate-300 truncate"
                  title={sessionId}
                >
                  {sessionId.slice(0, 13)}…
                </span>
              </div>
              <input
                value={userIdInput}
                onChange={(e) => setUserIdInput(e.target.value)}
                onBlur={handleUserIdBlur}
                placeholder="User ID (optional)"
                className="w-full bg-slate-900/70 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs focus:outline-none focus:border-cyan-500"
              />
              <label className="flex items-center justify-between cursor-pointer pt-1">
                <span className="text-slate-400">Data Consent</span>
                <span className="flex items-center gap-2">
                  <span
                    className={
                      consent
                        ? "text-[11px] font-semibold text-green-400"
                        : "text-[11px] font-semibold text-orange-400"
                    }
                  >
                    {consent ? "Granted" : "Denied"}
                  </span>
                  <input
                    type="checkbox"
                    className="sr-only peer"
                    checked={consent}
                    onChange={(e) => handleConsent(e.target.checked)}
                  />
                  <span className="relative w-10 h-5 bg-slate-600 rounded-full peer-checked:bg-green-500 transition-colors after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:w-4 after:h-4 after:bg-white after:rounded-full after:transition-transform peer-checked:after:translate-x-5"></span>
                </span>
              </label>
              <div className="flex justify-between pt-1">
                <span className="text-slate-500">Clicks</span>
                <span className="font-mono text-slate-200">{clickCount}</span>
              </div>
            </div>
          </Panel>

          <Panel title="Intent Radar">
            <IntentBars intent={intent} />
          </Panel>

          <ColdStartPanel coldStart={meta.cold_start} clickCount={clickCount} />
        </aside>

        <main className="lg:w-1/2 min-w-0 order-1 lg:order-2 space-y-4">
          <div className="bg-[#1e293b] rounded-xl border border-slate-700/60 p-4 space-y-4">
            <div className="flex gap-2 flex-wrap">
              {TABS.map((t) => (
                <button
                  key={t.id}
                  onClick={() => switchTab(t.id)}
                  className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all duration-200 ${
                    tab === t.id
                      ? "bg-cyan-600 text-white shadow"
                      : "bg-slate-700/60 text-slate-300 hover:bg-slate-700"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {tab === "search" && (
              <form onSubmit={handleSearchSubmit} className="flex gap-2">
                <input
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder='Try "running shoes" or "wool jacket"…'
                  className="flex-1 bg-slate-900/70 border border-slate-700 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-cyan-500"
                />
                <button className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-sm font-semibold transition-colors">
                  Search
                </button>
              </form>
            )}

            {tab === "complete_look" && (
              <form onSubmit={handleCtlSubmit} className="flex gap-2">
                <input
                  value={ctlInput}
                  onChange={(e) => setCtlInput(e.target.value)}
                  placeholder="Product ID e.g. prod_042"
                  className="flex-1 bg-slate-900/70 border border-slate-700 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-purple-500"
                />
                <button className="px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-sm font-semibold transition-colors">
                  Complete Look
                </button>
              </form>
            )}

            <div className="min-h-[24px]">
              {tab === "home_feed" && (
                <h2 className="text-sm font-semibold text-slate-200">
                  Top picks for you
                </h2>
              )}
              {tab === "search" && recs.length > 0 && (
                <h2 className="text-sm font-semibold text-slate-200 inline-flex items-center gap-2">
                  Results
                  <span className="text-[10px] uppercase tracking-wide bg-cyan-600/30 text-cyan-300 px-2 py-0.5 rounded-full">
                    Semantic Search
                  </span>
                </h2>
              )}
              {tab === "complete_look" && anchorTitle && (
                <h2 className="text-sm font-semibold text-slate-200">
                  Completing the look for:{" "}
                  <span className="text-purple-300">{anchorTitle}</span>
                </h2>
              )}
              {tab === "complete_look" && !anchorTitle && recs.length === 0 && (
                <h2 className="text-sm font-semibold text-slate-200">
                  Enter a product ID to build the outfit
                </h2>
              )}
              {tab === "search" && recs.length === 0 && !loading && !error && (
                <h2 className="text-sm font-semibold text-slate-200">
                  Type a query to search 500 products semantically
                </h2>
              )}
            </div>

            {error && (
              <div className="rounded-lg bg-red-500/10 border border-red-500/40 text-red-300 text-xs px-3 py-2">
                {error}
              </div>
            )}

            {loading ? (
              <Spinner />
            ) : recs.length > 0 ? (
              <div className="grid grid-cols-2 gap-3">
                {recs.map((product) => (
                  <ProductCard
                    key={product.product_id}
                    product={product}
                    onClick={handleCardClick}
                  />
                ))}
              </div>
            ) : (
              !error &&
              tab !== "home_feed" && (
                <div className="py-14 text-center text-sm text-slate-500">
                  Nothing to show yet.
                </div>
              )
            )}
          </div>
        </main>

        <aside className="lg:w-1/4 min-w-0 space-y-4 order-3">
          <LatencyMonitor latencyMs={meta.latency_ms || 0} />
          <ReasonCodesPanel codes={reasonCodes} />
          <AuditPreview />
          <StatsPanel recCount={recCount} currentModel={currentModel} />
        </aside>
      </div>
    </div>
  );
}

const bootEl = document.getElementById("boot");
if (bootEl) bootEl.remove();

ReactDOM.createRoot(document.getElementById("root")).render(<App />);
