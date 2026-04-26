import { Link, useParams } from "react-router-dom";
import { ArrowLeft, FileText, Construction } from "lucide-react";
import AppShell from "@/components/AppShell";

export default function Clause44Placeholder() {
  const { cid } = useParams();
  return (
    <AppShell>
      <main className="flex-1 px-4 md:px-10 py-8 max-w-[1200px] w-full">
        <Link
          to={`/clients/${cid}`}
          className="inline-flex items-center gap-2 text-xs text-gray-500 hover:text-gray-900 mb-6"
          data-testid="back-to-modules"
        >
          <ArrowLeft size={14} /> Back to utilities
        </Link>

        <div className="flex items-center gap-4 mb-2">
          <div className="h-12 w-12 rounded-sm border border-gray-200 bg-emerald-50 text-emerald-700 flex items-center justify-center">
            <FileText size={22} />
          </div>
          <div>
            <div className="section-label mb-1">Live Utility</div>
            <h1 className="font-display text-3xl md:text-4xl font-semibold tracking-tight text-gray-900">
              Clause 44 — 3CD
            </h1>
          </div>
        </div>
        <p className="text-sm text-gray-600 mt-3 max-w-2xl">
          Expenditure schedule with ITC + exclusion mapping, drill-down and Excel breakup.
        </p>

        <div className="mt-10 swiss-card p-10 text-center" data-testid="clause44-placeholder">
          <Construction className="mx-auto mb-4 text-gray-400" size={32} />
          <div className="font-display text-lg text-gray-900 font-semibold">
            Clause 44 module is enabled for this client
          </div>
          <p className="text-sm text-gray-600 mt-2 max-w-xl mx-auto">
            This utility ships from the existing AssureAI suite. Detailed implementation
            inside this preview pane is outside the scope of the §43B(h) module build.
          </p>
          <div className="mt-6">
            <Link to={`/clients/${cid}`} className="btn-outline-swiss inline-flex">
              Back to catalog
            </Link>
          </div>
        </div>
      </main>
    </AppShell>
  );
}
