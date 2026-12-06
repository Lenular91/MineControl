import { Boxes, Coffee, LayoutDashboard, Server, type LucideIcon } from "lucide-react";
import { NavLink, Outlet } from "react-router";

import { Block } from "@/components/brand/Block";
import { Toaster } from "@/components/feedback/Toaster";
import { BackendStatus } from "@/components/layout/BackendStatus";
import { cn } from "@/lib/utils";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

const NAV_ITEMS: readonly NavItem[] = [
  { to: "/", label: "Tableau de bord", icon: LayoutDashboard },
  { to: "/servers", label: "Serveurs", icon: Server },
  { to: "/versions", label: "Versions", icon: Boxes },
  { to: "/java", label: "Java", icon: Coffee },
];

function Logo() {
  return (
    <span className="flex items-center gap-2 text-lg font-bold tracking-tight">
      <Block color="--block-brand" className="size-6" />
      <span>
        Mine<span className="text-primary">Control</span>
      </span>
    </span>
  );
}

function NavLinks({ compact = false }: { compact?: boolean }) {
  return (
    <nav aria-label="Navigation principale" className={cn("flex gap-1", !compact && "flex-col")}>
      {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          end={to === "/"}
          className={({ isActive }) =>
            cn(
              "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-sidebar-foreground/75 transition-colors",
              "hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
              isActive && "bg-sidebar-accent text-sidebar-accent-foreground shadow-glow",
            )
          }
        >
          <Icon className="size-4" aria-hidden />
          <span className={cn(compact && "sr-only sm:not-sr-only")}>{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}

export function AppShell() {
  return (
    <div className="min-h-svh md:grid md:grid-cols-[15rem_1fr]">
      <aside className="hidden border-r border-sidebar-border bg-sidebar md:flex md:h-svh md:flex-col md:sticky md:top-0">
        <div className="flex h-14 items-center px-5">
          <Logo />
        </div>
        <div className="flex-1 px-3 py-2">
          <NavLinks />
        </div>
        <BackendStatus className="border-t border-sidebar-border px-5 py-4" />
      </aside>

      <header className="sticky top-0 z-10 flex h-14 items-center gap-4 border-b bg-sidebar/95 px-4 backdrop-blur md:hidden">
        <Logo />
        <div className="ml-auto">
          <NavLinks compact />
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl px-4 py-6 md:px-8 md:py-8">
        <Outlet />
        <BackendStatus className="mt-8 md:hidden" />
      </main>
      <Toaster />
    </div>
  );
}
