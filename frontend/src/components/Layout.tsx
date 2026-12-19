import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  FlaskConical,
  Globe,
  LogOut,
  Radar,
  Radio,
  Settings,
  ShieldCheck,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "@/lib/auth";

const NAV_ITEMS = [
  { to: "/", label: "Command Center", icon: Activity, end: true },
  { to: "/monitors", label: "Monitors", icon: Radar, end: false },
  { to: "/incidents", label: "Incidents", icon: AlertTriangle, end: false },
  { to: "/analytics", label: "Analytics", icon: BarChart3, end: false },
  { to: "/network-intelligence", label: "Network Intel", icon: Globe, end: false },
  { to: "/alerts", label: "Alert Center", icon: Bell, end: false },
  { to: "/status-pages", label: "Status Pages", icon: Radio, end: false },
  { to: "/simulation", label: "Simulation Lab", icon: FlaskConical, end: false },
  { to: "/settings", label: "Settings", icon: Settings, end: false },
];

export function Layout() {
  const { user, logout } = useAuth();

  return (
    <div className="flex min-h-screen bg-[#0b0d10] text-zinc-100">
      <aside className="hidden w-64 flex-col border-r border-[#1e242d] bg-[#0f1318] md:flex">
        <div className="flex items-center gap-3 border-b border-[#1e242d] px-5 py-4">
          <img src="/logo.png" alt="WatchDog" className="h-9 w-auto object-contain" />
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Main navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-teal-500/10 text-teal-300 border border-teal-500/20"
                    : "text-zinc-400 hover:bg-[#171c23] hover:text-zinc-100"
                }`
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-[#1e242d] p-4">
          <div className="mb-3 flex items-center justify-between text-xs text-zinc-400">
            <span className="truncate font-medium text-zinc-200">{user?.full_name}</span>
            {user?.is_demo && (
              <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-300">
                DEMO
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => void logout()}
            className="flex w-full items-center justify-center gap-2 rounded border border-[#262d38] px-3 py-1.5 text-xs font-medium text-zinc-300 hover:bg-[#171c23]"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </button>
        </div>
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-[#1e242d] bg-[#0f1318] px-6 py-3">
          <div className="flex items-center gap-2 text-xs text-zinc-400">
            <ShieldCheck className="h-4 w-4 text-teal-400" />
            <span>WatchDog Console</span>
          </div>
          <div className="flex items-center gap-4 md:hidden">
            {NAV_ITEMS.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                className="text-xs font-medium text-zinc-300 hover:text-teal-300"
              >
                {label}
              </NavLink>
            ))}
          </div>
        </header>

        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
