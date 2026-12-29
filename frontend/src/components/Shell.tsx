"use client";

import { Activity, FlaskConical, Gauge, ListChecks, LogOut, Settings } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useApi } from "@/lib/api";
import type { ApprovalItem, Me, ProviderHealth } from "@/lib/types";

const NAV = [
  { href: "/", label: "Command centre", icon: Gauge },
  { href: "/approvals", label: "Approvals", icon: ListChecks },
  { href: "/providers", label: "Providers", icon: Activity },
  { href: "/benchmark", label: "Benchmark", icon: FlaskConical },
  { href: "/settings", label: "Settings", icon: Settings },
];

export async function signOut() {
  await fetch("/api/session", { method: "DELETE" });
  window.location.assign("/login");
}

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const me = useApi<Me>("me");
  const queue = useApi<{ items: ApprovalItem[]; total: number }>("approvals", 15_000);
  const health = useApi<ProviderHealth>("providers/health", 30_000);
  const pending = queue.data?.total ?? 0;
  const simulated = [
    health.data?.mode === "sim" && "threat intelligence",
    health.data?.models.simulated && "model verdicts",
  ].filter(Boolean);

  return (
    <div className="md:grid md:min-h-screen md:grid-cols-[13rem_1fr]">
      <a href="#main" className="sr-only focus:not-sr-only">Skip to content</a>
      <nav aria-label="Main" className="border-b border-rule p-4 md:border-r md:border-b-0">
        <p className="font-serif text-xl">SentinelLedger</p>
        <ul className="mt-4 flex flex-wrap gap-x-4 gap-y-1 md:block">
          {NAV.map(({ href, label, icon: Icon }) => {
            const current = href === "/" ? pathname === "/" : pathname.startsWith(href);
            return (
              <li key={href}>
                <Link href={href} aria-current={current ? "page" : undefined}
                  className={`flex items-center gap-2 py-1.5 no-underline ${current ? "font-semibold" : "muted"}`}>
                  <Icon size={16} aria-hidden />
                  {label}
                  {href === "/approvals" && pending > 0 && <span className="tone-wait">{pending}</span>}
                </Link>
              </li>
            );
          })}
        </ul>
        {me.data && (
          <div className="muted mt-6 hidden md:block">
            <p>{me.data.actor}, {me.data.role}</p>
            <button type="button" onClick={signOut} className="mt-2 flex items-center gap-2">
              <LogOut size={14} aria-hidden />Sign out
            </button>
          </div>
        )}
      </nav>
      <main id="main" className="min-w-0 px-5 py-6 md:px-10">
        {simulated.length > 0 && (
          <p className="notice mb-6" role="note">
            Simulation is on: {simulated.join(" and ")} {simulated.length === 1 && health.data?.mode === "sim" ? "comes" : "come"} from fixed test rules, not from real services.
          </p>
        )}
        {children}
      </main>
    </div>
  );
}
