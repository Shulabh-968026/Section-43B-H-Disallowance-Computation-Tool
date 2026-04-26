import { Link, useLocation } from "react-router-dom";
import { Home, Shield, LogOut } from "lucide-react";

const LOGO = "https://static.prod-images.emergentagent.com/jobs/861e7699-8291-4c3f-974f-7395e5f4698a/images/984a90ec68b0fe53c7ddbad819a54ec0caee229215958ebac2f0756d264f79b3.png";

export default function AppShell({ children }) {
  const location = useLocation();
  const isClients = location.pathname.startsWith("/clients") && location.pathname.split("/").length <= 3;

  return (
    <div className="min-h-screen flex bg-white">
      <aside
        className="hidden md:flex w-[260px] shrink-0 border-r border-gray-200 bg-white flex-col"
        data-testid="app-sidebar"
      >
        <div className="px-5 pt-6 pb-5 border-b border-gray-200">
          <div className="flex items-center gap-3">
            <img src={LOGO} alt="logo" className="h-9 w-9 object-contain" />
            <div className="leading-tight">
              <div className="font-display text-base font-semibold text-gray-900">
                MSS × Assure
              </div>
              <div className="text-[10px] uppercase tracking-[0.14em] text-gray-500 font-semibold">
                Audit Utilities
              </div>
            </div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1">
          <Link
            to="/clients"
            data-testid="nav-clients"
            className={`flex items-center gap-3 px-3 py-2 text-sm rounded-sm border ${
              isClients
                ? "bg-gray-900 text-white border-gray-900"
                : "border-transparent text-gray-700 hover:bg-gray-50"
            }`}
          >
            <Home size={15} />
            All Clients
          </Link>
          <button
            data-testid="nav-users"
            disabled
            className="w-full flex items-center justify-between px-3 py-2 text-sm rounded-sm text-gray-400 hover:bg-gray-50 cursor-not-allowed"
            title="Coming soon"
          >
            <span className="flex items-center gap-3">
              <Shield size={15} />
              Users &amp; Access
            </span>
            <span className="text-[9px] uppercase tracking-wider border border-gray-200 px-1.5 py-0.5 rounded-sm">
              Soon
            </span>
          </button>
        </nav>

        <div className="border-t border-gray-200 px-4 py-4 text-xs">
          <div className="flex items-center gap-3">
            <div className="h-8 w-8 rounded-full bg-gray-900 text-white flex items-center justify-center font-semibold text-[11px]">
              SD
            </div>
            <div className="flex-1 min-w-0">
              <div className="font-medium text-gray-900 truncate">S Dhananjayan</div>
              <div className="text-[10px] text-gray-500 truncate">mssandco@gmail.com</div>
            </div>
            <LogOut size={14} className="text-gray-400" />
          </div>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">{children}</div>
    </div>
  );
}
