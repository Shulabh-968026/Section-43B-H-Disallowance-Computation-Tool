import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft, ArrowRightLeft, Scale, Building2, FileText, Receipt, FileSearch,
  Wrench, HeartHandshake, IndianRupee, Lock,
} from "lucide-react";
import { api } from "@/lib/api";
import AppShell from "@/components/AppShell";

const MODULES = [
  {
    key: "gst-recon",
    title: "GST Turnover Recon",
    desc: "Reconcile turnover declared in books against GSTR-1, GSTR-3B and GSTR-9.",
    Icon: ArrowRightLeft,
    enabled: false,
  },
  {
    key: "tds-recon",
    title: "TDS Disallowance & Recon",
    desc: "Identify Section 40(a)(ia) disallowances; reconcile TDS deducted vs deposited.",
    Icon: Scale,
    enabled: false,
  },
  {
    key: "43bh",
    title: "43BH MSME Disallowance",
    desc: "Section 43B(h) disallowance for delayed payments to MSME suppliers.",
    Icon: Building2,
    enabled: true,
  },
  {
    key: "clause44",
    title: "Clause 44 - 3CD",
    desc: "Expenditure schedule with ITC + exclusion mapping, drill-down and Excel breakup.",
    Icon: FileText,
    enabled: true,
  },
  {
    key: "tds-3cd",
    title: "TDS Clause 34 - 3CD",
    desc: "Tax deducted/collected at source disclosure with section-wise summary.",
    Icon: Receipt,
    enabled: false,
  },
  {
    key: "ais-26as",
    title: "AIS / TIS / 26AS Recon",
    desc: "Cross-walk income reported to books across AIS, TIS and Form 26AS.",
    Icon: FileSearch,
    enabled: false,
  },
  {
    key: "fixed-assets",
    title: "Fixed Assets",
    desc: "FAR continuity, additions, deletions and depreciation schedule.",
    Icon: Wrench,
    enabled: false,
  },
  {
    key: "balance-confirmation",
    title: "Balance Confirmation",
    desc: "Generate and track third-party balance confirmation requests.",
    Icon: HeartHandshake,
    enabled: false,
  },
  {
    key: "gst-refund",
    title: "GST Refund - 3CD Clause 31",
    desc: "Disclosure of refunds claimed and received under GST.",
    Icon: IndianRupee,
    enabled: false,
  },
];

export default function ClientModulesPage() {
  const { cid } = useParams();
  const navigate = useNavigate();
  const [client, setClient] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await api.get(`/clients/${cid}`);
        setClient(data);
      } catch {
        navigate("/clients", { replace: true });
      }
    })();
  }, [cid, navigate]);

  const open = (key) => {
    if (key === "43bh") navigate(`/clients/${cid}/utilities/43bh`);
    if (key === "clause44") navigate(`/clients/${cid}/utilities/clause44`);
  };

  const liveCount = MODULES.filter((m) => m.enabled).length;
  const soonCount = MODULES.length - liveCount;

  return (
    <AppShell>
      <main className="flex-1 px-4 md:px-10 py-8 max-w-[1400px] w-full">
        <Link
          to="/clients"
          className="inline-flex items-center gap-2 text-xs text-gray-500 hover:text-gray-900 mb-4"
          data-testid="back-to-clients"
        >
          <ArrowLeft size={14} /> All clients
        </Link>

        <div className="mb-10">
          <h1 className="font-display text-3xl md:text-4xl font-semibold tracking-tight text-gray-900">
            {client?.name || "Loading…"}
          </h1>
          {client && (
            <div className="mt-3 flex items-center gap-2 text-xs text-gray-600 font-mono">
              <span>FILE · {client.file_no}</span>
              <span className="text-gray-300">·</span>
              <span className="px-2 py-0.5 border border-emerald-200 bg-emerald-50 text-emerald-700 rounded-sm uppercase tracking-wider">
                {client.client_type}
              </span>
            </div>
          )}
        </div>

        <div className="flex items-end justify-between mb-6">
          <div>
            <div className="section-label mb-2">Utilities Catalog</div>
            <h2 className="font-display text-2xl font-semibold text-gray-900">Pick a utility</h2>
            <p className="text-sm text-gray-600 mt-2 max-w-2xl">
              The MSS × Assure utility shelf — small, well-built tools that complement
              AssureAI for the audit chores nobody enjoys. New utilities ship every few weeks.
            </p>
          </div>
          <div
            className="text-[10px] uppercase tracking-[0.12em] font-semibold text-gray-700 border border-gray-200 px-3 py-1.5 rounded-sm font-mono"
            data-testid="catalog-status"
          >
            {liveCount} Live · {soonCount} Coming Soon
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {MODULES.map((m) => {
            const Icon = m.Icon;
            return (
              <button
                key={m.key}
                onClick={() => m.enabled && open(m.key)}
                disabled={!m.enabled}
                className={`swiss-card p-5 text-left h-full ${
                  m.enabled ? "cursor-pointer" : "opacity-70 cursor-not-allowed"
                }`}
                data-testid={`module-${m.key}`}
              >
                <div className="flex items-start justify-between mb-6">
                  <div
                    className={`h-10 w-10 rounded-sm border flex items-center justify-center ${
                      m.enabled
                        ? "border-gray-200 bg-white text-gray-800"
                        : "border-gray-200 bg-gray-50 text-gray-400"
                    }`}
                  >
                    <Icon size={18} />
                  </div>
                  {m.enabled ? (
                    <span className="text-[10px] uppercase tracking-wider font-semibold px-2 py-1 border border-emerald-200 bg-emerald-50 text-emerald-700 rounded-sm">
                      Live
                    </span>
                  ) : (
                    <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider font-semibold px-2 py-1 border border-gray-200 bg-gray-50 text-gray-500 rounded-sm">
                      <Lock size={10} /> Coming Soon
                    </span>
                  )}
                </div>
                <div className={`font-display text-lg font-semibold ${m.enabled ? "text-gray-900" : "text-gray-700"}`}>
                  {m.title}
                </div>
                <div className="mt-2 text-xs text-gray-600 leading-relaxed line-clamp-3">
                  {m.desc}
                </div>
                <div className="mt-6 text-xs font-medium tracking-wider uppercase">
                  {m.enabled ? (
                    <span className="text-emerald-700">Open utility →</span>
                  ) : (
                    <span className="text-gray-400">Not yet available</span>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </main>
    </AppShell>
  );
}
