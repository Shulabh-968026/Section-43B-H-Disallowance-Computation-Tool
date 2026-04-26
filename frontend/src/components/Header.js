import { Link, useLocation } from "react-router-dom";
import { ShieldCheck } from "lucide-react";

const LOGO = "https://static.prod-images.emergentagent.com/jobs/861e7699-8291-4c3f-974f-7395e5f4698a/images/984a90ec68b0fe53c7ddbad819a54ec0caee229215958ebac2f0756d264f79b3.png";

export default function Header({ session }) {
  const location = useLocation();
  return (
    <header
      className="border-b border-gray-200 bg-white"
      data-testid="app-header"
    >
      <div className="max-w-[1600px] mx-auto px-4 md:px-8 py-4 flex items-center justify-between gap-4">
        <Link to="/" className="flex items-center gap-3" data-testid="header-logo-link">
          <img src={LOGO} alt="AssureAI" className="h-8 w-8 object-contain" />
          <div className="leading-tight">
            <div className="font-display text-base font-semibold text-gray-900">AssureAI</div>
            <div className="text-[10px] uppercase tracking-[0.12em] text-gray-500 font-semibold">
              §43B(h) MSME Disallowance
            </div>
          </div>
        </Link>

        <div className="hidden md:flex items-center gap-6 text-xs text-gray-600">
          <div className="flex items-center gap-2">
            <ShieldCheck size={14} className="text-emerald-600" />
            <span>Audit-grade FIFO matching engine</span>
          </div>
          {session?.id && (
            <div data-testid="header-session-info" className="font-mono">
              <span className="text-gray-500">SID:</span>{" "}
              <span className="text-gray-900">{session.id.slice(0, 8)}</span>
              {session.fy ? <span className="text-gray-500"> · FY {session.fy}</span> : null}
            </div>
          )}
          <div className="text-gray-400 font-mono">{location.pathname}</div>
        </div>
      </div>
    </header>
  );
}
