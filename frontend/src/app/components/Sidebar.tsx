"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

const navigation = [
  { name: "Overview", path: "/", icon: "◈" },
  { name: "Grid Intelligence", path: "/grid-intelligence", icon: "⌁" },
  { name: "Outage Analytics", path: "/outage-analytics", icon: "⚡" },
  { name: "Risk Assessment", path: "/risk-assessment", icon: "△" },
  { name: "Forecasting", path: "/forecasting", icon: "↗" },
  { name: "Geospatial Insights", path: "/geospatial-insights", icon: "◎" },
  { name: "Research & Reports", path: "/research-reports", icon: "▤" },
];

type BackendStatus = "checking" | "online" | "offline";

export default function Sidebar() {
  const pathname = usePathname();
  const [backendStatus, setBackendStatus] =
    useState<BackendStatus>("checking");

  useEffect(() => {
    let active = true;

    const checkBackend = async () => {
      try {
        const response = await fetch("/api/health", {
          cache: "no-store",
          signal: AbortSignal.timeout(5000),
        });

        if (active) {
          setBackendStatus(response.ok ? "online" : "offline");
        }
      } catch {
        if (active) setBackendStatus("offline");
      }
    };

    checkBackend();

    const interval = window.setInterval(checkBackend, 30000);

    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, []);

  const status = {
    checking: {
      label: "Checking backend",
      color: "bg-amber-400",
      text: "text-amber-400",
    },
    online: {
      label: "Backend connected",
      color: "bg-emerald-400",
      text: "text-emerald-400",
    },
    offline: {
      label: "Backend unavailable",
      color: "bg-rose-400",
      text: "text-rose-400",
    },
  }[backendStatus];

  return (
    <aside className="w-64 min-h-screen bg-[#0b1220] border-r border-white/10 p-6 flex flex-col shrink-0">
      <Link href="/" className="block mb-12">
        <div className="text-2xl font-bold tracking-[0.18em] text-white">
          INFRA<span className="text-cyan-400">WISE</span>
        </div>
        <div className="text-[10px] text-slate-500 tracking-[0.2em] mt-2">
          INFRASTRUCTURE INTELLIGENCE
        </div>
      </Link>

      <div className="text-[10px] tracking-[0.2em] text-slate-500 mb-4">
        ANALYTICS PLATFORM
      </div>

      <nav className="space-y-2">
        {navigation.map((item) => {
          const active = pathname === item.path;

          return (
            <Link
              key={item.path}
              href={item.path}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-3 px-4 py-3 rounded-lg text-sm transition ${
                active
                  ? "bg-cyan-400/10 text-cyan-300 border border-cyan-400/20"
                  : "text-slate-400 hover:bg-white/5 hover:text-white"
              }`}
            >
              <span className="text-lg">{item.icon}</span>
              {item.name}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto border border-white/10 rounded-xl p-4 bg-white/[0.02]">
        <div className="text-xs text-slate-400">PLATFORM STATUS</div>

        <div
          className={`flex items-center gap-2 mt-3 text-sm ${status.text}`}
          aria-live="polite"
        >
          <span className={`w-2 h-2 rounded-full ${status.color}`} />
          {status.label}
        </div>

        <div className="text-[10px] text-slate-600 mt-2">
          Research prototype · v1.0
        </div>
      </div>
    </aside>
  );
}